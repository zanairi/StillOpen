-- Companies we track and the job board each one uses.
CREATE TABLE companies (
    id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source  text NOT NULL CHECK (source IN ('greenhouse', 'lever', 'ashby')),
    slug    text NOT NULL,
    UNIQUE (source, slug)
);

-- One row per attempt to read a company's job board, including failed attempts.
-- started_at is when the board was contacted; loaded_at is when the result
-- reached this database. They differ when the database was down during a scan.
CREATE TABLE scans (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id     bigint NOT NULL REFERENCES companies (id),
    started_at     timestamptz NOT NULL,
    succeeded      boolean NOT NULL,
    posting_count  integer CHECK (posting_count >= 0),
    error          text,
    raw_path       text,
    loaded_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (company_id, started_at),
    -- A scan is either a success with a count or a failure with a reason.
    CHECK (
        (succeeded AND posting_count IS NOT NULL AND error IS NULL)
        OR (NOT succeeded AND error IS NOT NULL)
    )
);

-- The posting itself. A source never reuses an id, so (source, external_id)
-- identifies a posting and stops the same one from being stored twice.
CREATE TABLE postings (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id        bigint NOT NULL REFERENCES companies (id),
    source            text NOT NULL,
    external_id       text NOT NULL,
    title             text NOT NULL,
    location          text,
    url               text NOT NULL,
    description_html  text,
    first_published   timestamptz,
    UNIQUE (source, external_id)
);

CREATE INDEX postings_company_id_idx ON postings (company_id);

-- Which posting was seen in which scan. Open, closed and reopened are all
-- derived from this table.
CREATE TABLE sightings (
    posting_id  bigint NOT NULL REFERENCES postings (id),
    scan_id     bigint NOT NULL REFERENCES scans (id),
    PRIMARY KEY (posting_id, scan_id)
);

CREATE INDEX sightings_scan_id_idx ON sightings (scan_id);
