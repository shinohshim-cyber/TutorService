export type Observation = {
  id: string;
  memoryId: string;
  conceptId: string;
  label: string;
  confidence: number;
  expiresAt: string;
  sourceRevision: number;
};

export type Overview = {
  observationsPending: boolean;
  generatedAt: string;
  timezone: string;
  sessions: {total: number; open: number; closed: number};
  jobs: {status: string; count: number}[];
  activity: {date: string; questions: number; completed: number}[];
  memories: {type: string; status: string; count: number}[];
  documents: {owned: boolean; status: string; count: number}[];
  observations: {items: Observation[]};
  catalog: {
    concepts: {id: string; label: string}[];
    prerequisites: {before: string; after: string}[];
    source: string;
  };
};
