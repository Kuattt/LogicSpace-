import { readFile, readdir, stat, writeFile } from 'node:fs/promises'
import { join, relative, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const SUPPORTED_LICENSES = new Set(['MIT', 'ISC'])

class MissingLockPackageError extends Error {}

function lockPackagePath(fromPath, dependency, packages) {
  if (!packages || typeof packages !== 'object' || Array.isArray(packages)) {
    throw new Error('Invalid package-lock packages metadata: expected an object')
  }
  const segments = fromPath ? fromPath.split('/') : []
  for (let size = segments.length; size >= 0; size -= 1) {
    const base = segments.slice(0, size).join('/')
    const candidate = [base, 'node_modules', dependency].filter(Boolean).join('/')
    if (!Object.hasOwn(packages, candidate)) continue
    const metadata = packages[candidate]
    if (metadata === null || typeof metadata !== 'object' || Array.isArray(metadata)) {
      throw new Error(`Invalid package metadata for package-lock entry ${candidate}: expected an object`)
    }
    return candidate
  }
  throw new MissingLockPackageError(
    `Runtime dependency ${dependency} from ${fromPath || 'root'} is missing from package-lock.json`,
  )
}

export function runtimeClosure(lock, { installedPaths } = {}) {
  const packages = lock.packages
  const root = packages?.['']
  if (!root || !root.dependencies || typeof root.dependencies !== 'object') {
    throw new Error('package-lock.json has no root production dependencies')
  }
  const found = new Map()
  const visit = (packagePath, dependency, edge = 'dependency') => {
    let path
    try {
      path = lockPackagePath(packagePath, dependency, packages)
    } catch (error) {
      const optional = packages[packagePath]?.peerDependenciesMeta?.[dependency]?.optional === true
      if (error instanceof MissingLockPackageError && edge === 'optional-peer' && optional) return
      throw error
    }
    if (found.has(path)) return
    const metadata = packages[path]
    if (installedPaths && !installedPaths.has(path)) {
      if (edge === 'optional-peer' || edge === 'optional-dependency') return
      throw new Error(`Required production dependency ${path} is not installed`)
    }
    if (!metadata.version) throw new Error(`Runtime package ${path} has no locked version`)
    if (metadata.dev === true || metadata.devOptional === true) {
      if (edge === 'optional-peer' || edge === 'optional-dependency') return
      throw new Error(`Runtime dependency ${path} is marked dev-only in package-lock.json`)
    }
    if (typeof metadata.license !== 'string' || !metadata.license.trim()) {
      throw new Error(`Runtime dependency ${path} has missing license metadata`)
    }
    if (!SUPPORTED_LICENSES.has(metadata.license)) {
      throw new Error(`Runtime dependency ${path} has unsupported license metadata: ${metadata.license}`)
    }
    found.set(path, metadata)
    for (const child of Object.keys(metadata.dependencies ?? {}).sort()) visit(path, child)
    for (const child of Object.keys(metadata.optionalDependencies ?? {}).sort()) {
      visit(path, child, 'optional-dependency')
    }
    for (const child of Object.keys(metadata.peerDependencies ?? {}).sort()) {
      const optional = metadata.peerDependenciesMeta?.[child]?.optional === true
      visit(path, child, optional ? 'optional-peer' : 'peer')
    }
  }
  for (const dependency of Object.keys(root.dependencies).sort()) visit('', dependency)
  return [...found.entries()].sort(([left], [right]) => left.localeCompare(right))
}

export async function readPackageLicense(packageDirectory) {
  const files = await readdir(packageDirectory, { withFileTypes: true })
  const candidates = files
    .filter((entry) => entry.isFile() && /^(license|copying)(\.|$)/i.test(entry.name))
    .map((entry) => entry.name)
    .sort()
  if (!candidates.length) throw new Error(`Runtime package has no license text: ${packageDirectory}`)
  if (candidates.length !== 1) {
    throw new Error(`Runtime package has ambiguous license text files (${candidates.join(', ')}): ${packageDirectory}`)
  }
  const name = candidates[0]
  const text = await readFile(join(packageDirectory, name), 'utf8')
  if (!text.trim()) throw new Error(`Runtime package license text is empty or whitespace-only: ${packageDirectory}/${name}`)
  return { name, text }
}

export async function renderThirdPartyNotices({ root = process.cwd() } = {}) {
  root = resolve(root)
  const lock = JSON.parse(await readFile(join(root, 'package-lock.json'), 'utf8'))
  if (![2, 3].includes(lock.lockfileVersion)) {
    throw new Error(`Unsupported package-lock version: ${lock.lockfileVersion}`)
  }
  const installedPaths = new Set()
  for (const packagePath of Object.keys(lock.packages)) {
    try {
      const packageStat = await stat(join(root, packagePath))
      if (packageStat.isDirectory()) installedPaths.add(packagePath)
    } catch (error) {
      if (error.code !== 'ENOENT') throw error
    }
  }
  const packages = runtimeClosure(lock, { installedPaths })
  const sections = [
    `LogicSpace website — production runtime third-party notices`,
    `Generated from package-lock.json. Build-only dependencies are excluded.`,
  ]
  for (const [packagePath, metadata] of packages) {
    const packageDirectory = join(root, packagePath)
    const packageInfo = JSON.parse(await readFile(join(packageDirectory, 'package.json'), 'utf8'))
    if (packageInfo.version !== metadata.version) {
      throw new Error(`Installed package version differs from lockfile: ${packagePath}`)
    }
    if (packageInfo.license !== metadata.license) {
      throw new Error(`Installed package license differs from lockfile: ${packagePath}`)
    }
    const { name: licenseName, text } = await readPackageLicense(packageDirectory)
    sections.push(
      [
        '------------------------------------------------------------',
        `Package: ${packageInfo.name}`,
        `Version: ${metadata.version}`,
        `SPDX license identifier: ${metadata.license}`,
        `License file: ${relative(root, join(packageDirectory, licenseName)).replaceAll('\\', '/')}`,
        '',
        text.trimEnd(),
      ].join('\n'),
    )
  }
  return {
    text: `${sections.join('\n\n')}\n`,
    packages: packages.map(([packagePath, metadata]) => ({
      packagePath, version: metadata.version, license: metadata.license,
    })),
  }
}

export async function generateThirdPartyNotices({ root = process.cwd(), outputDirectory = join(root, 'dist') } = {}) {
  root = resolve(root)
  const { text, packages } = await renderThirdPartyNotices({ root })
  await writeFile(join(outputDirectory, 'THIRD_PARTY_NOTICES.txt'), text, 'utf8')
  return packages
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try {
    const packages = await generateThirdPartyNotices()
    console.log(`Generated dist/THIRD_PARTY_NOTICES.txt for ${packages.length} production runtime packages`)
  } catch (error) {
    console.error(`Third-party notice generation failed: ${error.message}`)
    process.exitCode = 1
  }
}
