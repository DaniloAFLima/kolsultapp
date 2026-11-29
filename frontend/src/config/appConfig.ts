import rawConfig from '../../../config/appConfig.json';

export interface AreaConfig {
  code: string;
  name: string;
}

export interface CompanyModelConfig {
  id: 'Konsultbolag' | 'Bemanning' | 'Konsultmäklare' | 'Hybrid';
  labelSv: string;
  labelEn: string;
  shortLabel: string;
  description: string;
}

export interface TrustBadgeConfig {
  id: 'almega_kompetensforetagen' | 'innovationsforetagen' | 'kollektivavtal';
  label: string;
  shortLabel: string;
  description: string;
}

export interface AppConfig {
  brand: {
    name: string;
    tagline: string;
    subtitle: string;
    metaTitleTemplate: string;
    metaDescriptionTemplate: string;
    userAgentTemplate: string;
  };
  scope: {
    regionDisplayName: string;
    countryCode: string;
    county: AreaConfig;
    primaryMunicipality: AreaConfig;
    metroMunicipalities?: AreaConfig[];
    lookbackDaysDefault: number;
  };
  taxonomy: {
    companyModels: CompanyModelConfig[];
    verticals: string[];
    seniorityProfiles: string[];
    trustBadges: TrustBadgeConfig[];
  };
}

export const appConfig = rawConfig as AppConfig;

export function formatBrandTemplate(template: string, brandName = appConfig.brand.name): string {
  return template.replace(/\{brandName\}/g, brandName);
}

/** Format canonical 10-digit org_nr as XXXXXX-XXXX strictly for human UI display. */
export function formatOrgNrDisplay(orgNr: string): string {
  const digits = orgNr.replace(/[^0-9]/g, '');
  if (digits.length === 10) {
    return `${digits.slice(0, 6)}-${digits.slice(6)}`;
  }
  return orgNr;
}
