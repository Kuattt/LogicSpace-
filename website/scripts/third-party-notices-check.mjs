import { strict as assert } from 'node:assert'
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import test from 'node:test'
import { generateThirdPartyNotices } from './third-party-notices.mjs'
import { verifyProductionNotices } from './verify-production-notices.mjs'

async function fixture(t, {
  license = 'MIT', packageLicense = license, missingLicenseFile = false,
  licenseText = 'License text for runtime-root', ambiguousLicenseFiles = false,
  productionPeer = false, optionalPeer = false,
} = {}) {
  const root = await mkdtemp(join(tmpdir(), 'logicspace-notices-'))
  t.after(() => rm(root, { recursive: true, force: true }))
  await mkdir(join(root, 'node_modules', 'runtime-root'), { recursive: true })
  await mkdir(join(root, 'node_modules', 'runtime-transitive'), { recursive: true })
  await mkdir(join(root, 'node_modules', 'dev-only'), { recursive: true })
  await mkdir(join(root, 'dist'))
  const lock = {
    name: 'fixture',
    lockfileVersion: 3,
    packages: {
      '': { dependencies: { 'runtime-root': '1.0.0' }, devDependencies: { 'dev-only': '1.0.0' } },
      'node_modules/runtime-root': {
        version: '1.0.0', license, dependencies: { 'runtime-transitive': '2.0.0' },
      },
      'node_modules/runtime-transitive': { version: '2.0.0', license: 'ISC' },
      'node_modules/dev-only': { version: '1.0.0', license: 'UNLICENSED', dev: true },
    },
  }
  if (productionPeer || optionalPeer) {
    lock.packages['node_modules/runtime-root'].peerDependencies = { 'peer-only': '3.x' }
    if (optionalPeer) {
      lock.packages['node_modules/runtime-root'].peerDependenciesMeta = {
        'peer-only': { optional: true },
      }
    }
    lock.packages['node_modules/peer-only'] = { version: '3.0.0', license: 'MIT' }
    if (!optionalPeer) await mkdir(join(root, 'node_modules', 'peer-only'), { recursive: true })
  }
  await writeFile(join(root, 'package-lock.json'), JSON.stringify(lock))
  for (const [directory, name, version, pkgLicense] of [
    ['runtime-root', 'runtime-root', '1.0.0', packageLicense],
    ['runtime-transitive', 'runtime-transitive', '2.0.0', 'ISC'],
    ['dev-only', 'dev-only', '1.0.0', 'UNLICENSED'],
    ...(productionPeer
      ? [['peer-only', 'peer-only', '3.0.0', 'MIT']]
      : []),
  ]) {
    const packageDirectory = join(root, 'node_modules', directory)
    await writeFile(join(packageDirectory, 'package.json'), JSON.stringify({ name, version, license: pkgLicense }))
    if (!(missingLicenseFile && directory === 'runtime-root')) {
      await writeFile(join(packageDirectory, 'LICENSE'), name === 'runtime-root' ? licenseText : `License text for ${name}`)
      if (ambiguousLicenseFiles && name === 'runtime-root') {
        await writeFile(join(packageDirectory, 'COPYING'), 'Second possible license text')
      }
    }
  }
  return root
}

test('generates production notices from direct and transitive runtime dependencies only', async (t) => {
  const root = await fixture(t)
  const packages = await generateThirdPartyNotices({ root })
  assert.deepEqual(packages.map((entry) => entry.packagePath), [
    'node_modules/runtime-root',
    'node_modules/runtime-transitive',
  ])
  const output = await readFile(join(root, 'dist', 'THIRD_PARTY_NOTICES.txt'), 'utf8')
  assert.match(output, /Package: runtime-root[\s\S]*SPDX license identifier: MIT[\s\S]*License text for runtime-root/)
  assert.match(output, /Package: runtime-transitive[\s\S]*SPDX license identifier: ISC[\s\S]*License text for runtime-transitive/)
  assert.ok(output.includes('License text for runtime-root'))
  assert.ok(output.includes('License text for runtime-transitive'))
  assert.doesNotMatch(output, /dev-only/)
})

test('fails for missing or unsupported runtime license metadata', async (t) => {
  const missing = await fixture(t, { license: '' })
  await assert.rejects(generateThirdPartyNotices({ root: missing }), /missing license metadata/)
  const unsupported = await fixture(t, { license: 'MPL-2.0' })
  await assert.rejects(generateThirdPartyNotices({ root: unsupported }), /unsupported license metadata/)
})

test('fails when an allowed runtime license has no included license text', async (t) => {
  const root = await fixture(t, { missingLicenseFile: true })
  await assert.rejects(generateThirdPartyNotices({ root }), /has no license text/)
})

test('rejects empty and whitespace-only runtime license files', async (t) => {
  for (const licenseText of ['', ' \n\t ']) {
    const root = await fixture(t, { licenseText })
    await assert.rejects(generateThirdPartyNotices({ root }), /empty or whitespace-only/)
  }
})

test('rejects ambiguous license text files instead of silently choosing one', async (t) => {
  const root = await fixture(t, { ambiguousLicenseFiles: true })
  await assert.rejects(generateThirdPartyNotices({ root }), /ambiguous license text files/)
})

test('fails when installed package metadata disagrees with the lockfile', async (t) => {
  const root = await fixture(t, { packageLicense: 'ISC' })
  await assert.rejects(generateThirdPartyNotices({ root }), /license differs from lockfile/)
})

test('includes a production peer dependency reachable only through a peer edge', async (t) => {
  const root = await fixture(t, { productionPeer: true })
  const packages = await generateThirdPartyNotices({ root })
  assert.ok(packages.some(({ packagePath }) => packagePath === 'node_modules/peer-only'))
})

test('includes an installed optional peer but ignores an absent optional peer', async (t) => {
  const absentRoot = await fixture(t, { optionalPeer: true })
  const absent = await generateThirdPartyNotices({ root: absentRoot })
  assert.ok(!absent.some(({ packagePath }) => packagePath.endsWith('/peer-only')))

  const installedRoot = await fixture(t, { optionalPeer: true })
  await mkdir(join(installedRoot, 'node_modules', 'peer-only'), { recursive: true })
  await writeFile(join(installedRoot, 'node_modules', 'peer-only', 'package.json'), JSON.stringify({
    name: 'peer-only', version: '3.0.0', license: 'MIT',
  }))
  await writeFile(join(installedRoot, 'node_modules', 'peer-only', 'LICENSE'), 'Peer license text')
  const installed = await generateThirdPartyNotices({ root: installedRoot })
  assert.ok(installed.some(({ packagePath }) => packagePath === 'node_modules/peer-only'))
})

test('skips an optional peer absent from the lockfile and installation, but rejects a required peer', async (t) => {
  const optionalRoot = await fixture(t, { optionalPeer: true })
  const optionalLockPath = join(optionalRoot, 'package-lock.json')
  const optionalLock = JSON.parse(await readFile(optionalLockPath, 'utf8'))
  delete optionalLock.packages['node_modules/peer-only']
  await writeFile(optionalLockPath, JSON.stringify(optionalLock))

  const packages = await generateThirdPartyNotices({ root: optionalRoot })
  assert.ok(!packages.some(({ packagePath }) => packagePath.endsWith('/peer-only')))

  const requiredRoot = await fixture(t, { optionalPeer: true })
  const requiredLockPath = join(requiredRoot, 'package-lock.json')
  const requiredLock = JSON.parse(await readFile(requiredLockPath, 'utf8'))
  delete requiredLock.packages['node_modules/peer-only']
  delete requiredLock.packages['node_modules/runtime-root'].peerDependenciesMeta
  await writeFile(requiredLockPath, JSON.stringify(requiredLock))

  await assert.rejects(
    generateThirdPartyNotices({ root: requiredRoot }),
    /Runtime dependency peer-only from node_modules\/runtime-root is missing from package-lock\.json/,
  )
})

test('rejects invalid metadata for an optional peer instead of treating it as absent', async (t) => {
  for (const invalidMetadata of [null, false, 0, '', []]) {
    const root = await fixture(t, { optionalPeer: true })
    const lockPath = join(root, 'package-lock.json')
    const lock = JSON.parse(await readFile(lockPath, 'utf8'))
    lock.packages['node_modules/peer-only'] = invalidMetadata
    await writeFile(lockPath, JSON.stringify(lock))

    await assert.rejects(
      generateThirdPartyNotices({ root }),
      /Invalid package metadata for package-lock entry node_modules\/peer-only/,
      `metadata ${JSON.stringify(invalidMetadata)} must not be treated as an absent package`,
    )
  }
})

test('production verification rejects stale entries and requires the real HTML link and file', async (t) => {
  const root = await fixture(t)
  await generateThirdPartyNotices({ root })
  await writeFile(join(root, 'dist', 'index.html'), '<html><body><a href="/THIRD_PARTY_NOTICES.txt">Notices</a></body></html>')
  await verifyProductionNotices({ root })

  const noticePath = join(root, 'dist', 'THIRD_PARTY_NOTICES.txt')
  const generated = await readFile(noticePath, 'utf8')
  await writeFile(noticePath, `${generated}\nPackage: removed-package\n`)
  await assert.rejects(verifyProductionNotices({ root }), /exactly match/)
  await writeFile(noticePath, generated)
  await writeFile(join(root, 'dist', 'index.html'), '<html><body>No notice link</body></html>')
  await assert.rejects(verifyProductionNotices({ root }), /no link/)
  await writeFile(join(root, 'dist', 'index.html'), '<a href="/THIRD_PARTY_NOTICES.txt">Notices</a>')
  await rm(noticePath)
  await assert.rejects(verifyProductionNotices({ root }), /ENOENT/)
})
