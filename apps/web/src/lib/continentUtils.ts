export const COUNTRY_TO_CONTINENT: Record<string, string> = {
  US: 'NA', CA: 'NA', MX: 'NA',
  BR: 'SA', AR: 'SA', CO: 'SA', CL: 'SA', PE: 'SA',
  GB: 'EU', FR: 'EU', DE: 'EU', NL: 'EU', RU: 'EU', UA: 'EU', PL: 'EU', IT: 'EU', ES: 'EU', SE: 'EU',
  CN: 'AS', JP: 'AS', KR: 'AS', IN: 'AS', SG: 'AS', TW: 'AS', HK: 'AS', TH: 'AS', VN: 'AS', ID: 'AS',
  AU: 'OC', NZ: 'OC',
  ZA: 'AF', NG: 'AF', KE: 'AF', EG: 'AF', GH: 'AF',
};

export const CONTINENT_LABELS: Record<string, string> = {
  NA: 'NORTH AMERICA',
  SA: 'SOUTH AMERICA',
  EU: 'EUROPE',
  AS: 'ASIA-PACIFIC',
  OC: 'OCEANIA',
  AF: 'AFRICA',
  OT: 'OTHER',
};

export const CONTINENT_COLORS: Record<string, string> = {
  NA: '#4A9EFF',
  SA: '#2A9D8F',
  EU: '#E63946',
  AS: '#F4A261',
  OC: '#9B59B6',
  AF: '#E6864A',
  OT: '#64748B',
};

export function getContinent(countryCode: string): string {
  return COUNTRY_TO_CONTINENT[countryCode] || 'OT';
}
