import { lstat, readFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { renderThirdPartyNotices } from './third-party-notices.mjs'

export async function verifyProductionNotices({ root = process.cwd() } = {}) {
  root = resolve(root)
  const outputPath = join(root, 'dist', 'THIRD_PARTY_NOTICES.txt')
  const htmlPath = join(root, 'dist', 'index.html')
  const expected = await renderThirdPartyNotices({ root })
  const [output, html] = await Promise.all([
    readFile(outputPath, 'utf8'),
    readFile(htmlPath, 'utf8'),
  ])
  if (!expected.text.trim()) throw new Error('Expected production notice text is empty')
  if (output !== expected.text) {
    throw new Error('Production notices do not exactly match the locked runtime package/version/license set')
  }
  const noticeLink = /<a\b[^>]*\bhref\s*=\s*(["'])\/THIRD_PARTY_NOTICES\.txt\1[^>]*>/i
  if (!noticeLink.test(html)) throw new Error('Production HTML has no link to /THIRD_PARTY_NOTICES.txt')
  const noticeStat = await lstat(outputPath)
  if (!noticeStat.isFile() || noticeStat.size === 0) {
    throw new Error('Linked production notice file is missing, not a regular file, or empty')
  }
  return { packages: expected.packages, outputPath, htmlPath }
}

async function main() {
  const result = await verifyProductionNotices()
  console.log(`Verified exact notices for ${result.packages.length} production runtime packages and the production HTML link`)
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try {
    await main()
  } catch (error) {
    console.error(`Production notice verification failed: ${error.message}`)
    process.exitCode = 1
  }
}
