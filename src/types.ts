export type Status = "bevestigd" | "niet bevestigd";
export type Reliability = "hoog" | "midden" | "laag";

export interface Source {
  name: string;
  url: string;
}

export interface KnownLocation {
  id: string;
  order: number;
  title: string;
  description: string;
  date: string; // ISO yyyy-mm-dd
  dateLabel: string;
  status: Status;
  reliability: Reliability;
  reliabilityNote: string;
  lat: number;
  lon: number;
  approximate: boolean;
  radiusM: number;
  coordinateSource: string;
  coordinateSourceUrl: string;
  sources: Source[];
}

export interface RelatedCase {
  id: string;
  place: string;
  year: number;
  lat: number;
  lon: number;
  sourceName: string;
  sourceUrl: string;
  statusNote: string;
}

export interface RouteData {
  from: string;
  to: string;
  distanceM: number;
  durationS: number;
  coordinates: [number, number][];
}

export interface RoutesFile {
  generatedAt: string;
  engine: string;
  note: string;
  routes: RouteData[];
}

export interface TimelineEntry {
  label: string;
  note?: string;
  locationIds: string[];
}

export interface CaseConfig {
  locations: KnownLocation[];
  related: RelatedCase[];
  routes: RoutesFile;
  timeline: TimelineEntry[];
  /** Jaar van de historische kaart, en het punt dat als eerste in beeld komt. */
  historic: { year: number; firstId: string };
  circlesKm: number[];
  /** Zoomniveau bij klikken op een tijdlijnpunt. */
  focusZoom: number;
  confirmedText: string;
  unconfirmedText: string;
  routeText: string;
}
