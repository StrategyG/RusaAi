PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS accounts(owner_id TEXT,account_id TEXT PRIMARY KEY,alias TEXT, UNIQUE(owner_id,account_id));
CREATE TABLE IF NOT EXISTS connections(owner_id TEXT,account_id TEXT,connection_id TEXT PRIMARY KEY,
 provider TEXT,workspace_id TEXT,auth_epoch INTEGER DEFAULT 1,enabled INTEGER DEFAULT 1,
 UNIQUE(owner_id,account_id,connection_id), FOREIGN KEY(owner_id,account_id) REFERENCES accounts(owner_id,account_id));
CREATE TABLE IF NOT EXISTS drafts(owner_id TEXT,account_id TEXT,draft_id TEXT PRIMARY KEY,version INTEGER,
 UNIQUE(owner_id,account_id,draft_id), FOREIGN KEY(owner_id,account_id) REFERENCES accounts(owner_id,account_id));
CREATE TABLE IF NOT EXISTS versions(owner_id TEXT,account_id TEXT,draft_id TEXT,version INTEGER,cipher BLOB,
 PRIMARY KEY(owner_id,account_id,draft_id,version), FOREIGN KEY(owner_id,account_id,draft_id) REFERENCES drafts(owner_id,account_id,draft_id));
CREATE TABLE IF NOT EXISTS plans(owner_id TEXT, account_id TEXT, plan_id TEXT PRIMARY KEY, connection_id TEXT,
 draft_id TEXT, version INTEGER, page_id TEXT, revision INTEGER, workspace_id TEXT,auth_epoch INTEGER,
 schema_id TEXT, created_at REAL,expires_at REAL,fingerprint TEXT,state TEXT DEFAULT 'PENDING',decided_at REAL,
 UNIQUE(owner_id,account_id,plan_id),
 FOREIGN KEY(owner_id,account_id,connection_id) REFERENCES connections(owner_id,account_id,connection_id),
 FOREIGN KEY(owner_id,account_id,draft_id,version) REFERENCES versions(owner_id,account_id,draft_id,version));
-- Approval decision lives on the plan. The job retains its unique approval request.
CREATE TABLE IF NOT EXISTS jobs(owner_id TEXT NOT NULL, account_id TEXT NOT NULL, job_id TEXT PRIMARY KEY,
 plan_id TEXT UNIQUE, provider TEXT NOT NULL, workspace_id TEXT NOT NULL,page_id TEXT NOT NULL,
 idem_key TEXT,digest TEXT,state TEXT DEFAULT 'QUEUED',claim_count INTEGER DEFAULT 0 CHECK(claim_count IN (0,1)),
 block_id TEXT,reason TEXT,updated_at REAL,result_url TEXT,
 FOREIGN KEY(owner_id,account_id,plan_id) REFERENCES plans(owner_id,account_id,plan_id));
CREATE UNIQUE INDEX IF NOT EXISTS active_target ON jobs(owner_id,provider,workspace_id,page_id)
 WHERE state IN ('QUEUED','DISPATCHING','VERIFYING','UNKNOWN');
CREATE INDEX IF NOT EXISTS queue ON jobs(owner_id,account_id,state);
CREATE INDEX IF NOT EXISTS history ON jobs(owner_id,account_id,updated_at,job_id);
CREATE TABLE IF NOT EXISTS audit(job_id TEXT,state TEXT,reason TEXT,at REAL);
CREATE TRIGGER IF NOT EXISTS enqueue AFTER INSERT ON jobs BEGIN
 INSERT INTO audit VALUES(new.job_id,new.state,new.reason,new.updated_at);
END;
CREATE TRIGGER IF NOT EXISTS transition AFTER UPDATE OF state ON jobs BEGIN
 INSERT INTO audit VALUES(new.job_id,new.state,new.reason,new.updated_at);
END;

CREATE TRIGGER IF NOT EXISTS valid_transition BEFORE UPDATE OF state ON jobs
WHEN NOT (
 (old.state='QUEUED' AND new.state IN ('CANCELLED','BLOCKED','DISPATCHING')) OR
 (old.state='DISPATCHING' AND new.state IN ('BLOCKED','VERIFYING','FAILED','UNKNOWN')) OR
 (old.state='VERIFYING' AND new.state IN ('SUCCEEDED','UNKNOWN')) OR
 (old.state='UNKNOWN' AND new.state IN ('VERIFYING','FAILED'))
)
BEGIN SELECT RAISE(ABORT,'INVALID_TRANSITION'); END;
