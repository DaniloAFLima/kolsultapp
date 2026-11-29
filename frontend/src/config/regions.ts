import rawRegions from '../../../config/regions.json';
import type { RegionId, RegionOption } from '../api/types';

export interface RawRegionsFile {
  defaultRegionId: RegionId;
  allOption: {
    id: 'all';
    displayName: string;
    shortName: string;
    linkedInLabel: string;
    linkedInQuery: string;
  };
  regions: {
    id: RegionId;
    displayName: string;
    shortName: string;
    isDefault?: boolean;
    county: { code: string; name: string };
    linkedInLabel: string;
    linkedInQuery: string;
  }[];
}

const typedRegions = rawRegions as RawRegionsFile;

export const DEFAULT_REGION_ID: RegionId = typedRegions.defaultRegionId;

export const ALL_REGION_OPTIONS: RegionOption[] = [
  ...typedRegions.regions.map((r) => ({
    id: r.id,
    displayName: r.displayName,
    shortName: r.shortName,
    countyCode: r.county.code,
    countyName: r.county.name,
    linkedInLabel: r.linkedInLabel,
    linkedInQuery: r.linkedInQuery,
    isDefault: Boolean(r.isDefault),
  })),
  {
    id: 'all',
    displayName: typedRegions.allOption.displayName,
    shortName: typedRegions.allOption.shortName,
    countyCode: null,
    countyName: 'Sweden (4 Tech & Engineering Hubs)',
    linkedInLabel: typedRegions.allOption.linkedInLabel,
    linkedInQuery: typedRegions.allOption.linkedInQuery,
    isDefault: false,
  },
];

export const VALID_REGION_IDS = new Set<string>(ALL_REGION_OPTIONS.map((r) => r.id));

export function getRegionOption(regionId: RegionId): RegionOption {
  return ALL_REGION_OPTIONS.find((r) => r.id === regionId) ?? ALL_REGION_OPTIONS[0];
}
