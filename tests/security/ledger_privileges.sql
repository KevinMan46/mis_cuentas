BEGIN;
SET LOCAL ROLE ledger_runtime;
DO $$
DECLARE
    owner_id bigint;
    new_account bigint;
BEGIN
    IF has_schema_privilege(current_user, 'ledger', 'CREATE')
       OR has_table_privilege(current_user, 'ledger.ledger_admin', 'INSERT,UPDATE,DELETE,TRUNCATE')
       OR has_table_privilege(current_user, 'ledger.ledger_sessions', 'UPDATE,TRUNCATE')
       OR has_table_privilege(current_user, 'ledger.ledger_alembic_version', 'SELECT,UPDATE')
    THEN
        RAISE EXCEPTION 'Excess ledger runtime privileges';
    END IF;
    PERFORM password_hash FROM ledger.ledger_admin;
    INSERT INTO ledger.clients(first_name,last_name) VALUES ('Role','Test') RETURNING id INTO owner_id;
    INSERT INTO ledger.accounts(client_id,initial_amount) VALUES (owner_id,0) RETURNING id INTO new_account;
    INSERT INTO ledger.inputs(account_id,input_amount) VALUES (new_account,-100);
END $$;
ROLLBACK;
