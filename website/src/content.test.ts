import { describe, expect, it } from 'vitest'
import {
  docs,
  features,
  RELEASE,
  searchDocs,
  SHA256,
  SOURCE_ZIP,
  WINDOWS_PORTABLE,
  WINDOWS_PORTABLE_SHA256,
  WINDOWS_SETUP,
  WINDOWS_SETUP_SHA256,
  t,
} from './content'
import { halfAdder } from './CircuitDemo'

describe('interactive circuit illustration', () => {
  it.each([
    [0, 0, 0, 0],
    [0, 1, 1, 0],
    [1, 0, 1, 0],
    [1, 1, 0, 1],
  ] as const)('half adder %i + %i yields SUM %i and CARRY %i', (a, b, sum, carry) => {
    expect(halfAdder(a, b)).toEqual({ sum, carry })
  })
})

describe('published content', () => {
  it('has unique documentation routes and valid feature destinations', () => {
    const slugs = docs.map((doc) => doc.slug)
    expect(new Set(slugs).size).toBe(slugs.length)
    expect(docs.length).toBeGreaterThanOrEqual(10)
    expect(slugs).toContain('linux-guide')
    expect(slugs).toContain('windows-guide')
    expect(slugs).toContain('known-limitations')
    for (const feature of features) expect(slugs).toContain(feature.doc)
  })

  it('searches each active language without hiding the full index', () => {
    expect(searchDocs('', 'en')).toHaveLength(docs.length)
    expect(searchDocs('flip-flop', 'en').length).toBeGreaterThan(0)
    expect(searchDocs('триггер', 'ru').length).toBeGreaterThan(0)
    expect(searchDocs('not-an-actual-topic', 'en')).toHaveLength(0)
  })

  it('points to the published 3.2.0 assets and their verified digests', () => {
    expect(RELEASE).toBe('https://github.com/Kuattt/LogicSpace-/releases/tag/v3.2.0')
    expect(SOURCE_ZIP).toBe(
      'https://github.com/Kuattt/LogicSpace-/releases/download/v3.2.0/LogicSpace-3.2.0-source.zip',
    )
    expect(WINDOWS_SETUP).toBe(
      'https://github.com/Kuattt/LogicSpace-/releases/download/v3.2.0/LogicSpace-Setup.exe',
    )
    expect(WINDOWS_PORTABLE).toBe(
      'https://github.com/Kuattt/LogicSpace-/releases/download/v3.2.0/LogicSpace-Windows-x64.zip',
    )
    expect(SHA256).toBe('f4e6da864b3e556befb505276968ef73226340e0c57a3f1101968d80d0d70653')
    expect(WINDOWS_SETUP_SHA256).toBe(
      '634364591ea02e7aa19bc551cd6526bce676d7479189215df6fa8aeb3e187d2e',
    )
    expect(WINDOWS_PORTABLE_SHA256).toBe(
      'b5274accd81cf97e9e2ac0512ba54399b085108da4338b95b34cabe0fb92db88',
    )
  })

  it('keeps English and Russian copy distinct', () => {
    expect(t('Download', 'Скачать')).toEqual({ en: 'Download', ru: 'Скачать' })
    for (const doc of docs) {
      expect(doc.title.en).toBeTruthy()
      expect(doc.title.ru).toBeTruthy()
    }
  })
})
