CREATE CONSTRAINT tutor_concept_v1 IF NOT EXISTS FOR (n:TutorConcept) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT tutor_chunk_v1 IF NOT EXISTS FOR (n:TutorDocumentChunk) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT tutor_student_v1 IF NOT EXISTS FOR (n:TutorStudent) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT tutor_observation_v1 IF NOT EXISTS FOR (n:TutorObservation) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT tutor_scope_v1 IF NOT EXISTS FOR (n:TutorGraphScope) REQUIRE n.key IS UNIQUE;
CREATE CONSTRAINT tutor_schema_v1 IF NOT EXISTS FOR (n:TutorGraphSchema) REQUIRE n.version IS UNIQUE;
