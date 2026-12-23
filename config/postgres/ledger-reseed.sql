-- After a verified import into a fresh database, with writers stopped.
BEGIN;
LOCK TABLE ledger.clients, ledger.accounts, ledger.inputs IN ACCESS EXCLUSIVE MODE;
SELECT setval(pg_get_serial_sequence('ledger.clients','id'), coalesce(max(id),1), max(id) IS NOT NULL) FROM ledger.clients;
SELECT setval(pg_get_serial_sequence('ledger.accounts','id'), coalesce(max(id),1), max(id) IS NOT NULL) FROM ledger.accounts;
SELECT setval(pg_get_serial_sequence('ledger.inputs','id'), coalesce(max(id),1), max(id) IS NOT NULL) FROM ledger.inputs;
COMMIT;
