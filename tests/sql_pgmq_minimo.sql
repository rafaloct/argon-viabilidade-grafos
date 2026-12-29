-- O mínimo de pgmq e pg_cron para testar a proposta 026 num Postgres comum. Mesmos nomes e retornos da pgmq 1.5.
CREATE SCHEMA pgmq; CREATE SCHEMA cron;
CREATE TABLE cron.job (jobname text PRIMARY KEY, schedule text, command text);
CREATE FUNCTION cron.schedule(n text, s text, c text) RETURNS bigint LANGUAGE sql AS $$ INSERT INTO cron.job VALUES (n, s, c); SELECT 1::bigint $$;
CREATE FUNCTION cron.unschedule(n text) RETURNS boolean LANGUAGE sql AS $$ DELETE FROM cron.job WHERE jobname = n; SELECT true $$;
CREATE FUNCTION pgmq.create(q text) RETURNS void LANGUAGE plpgsql AS $$ BEGIN
  EXECUTE format('CREATE TABLE pgmq.%I (msg_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, read_ct int NOT NULL DEFAULT 0, enqueued_at timestamptz NOT NULL DEFAULT now(), vt timestamptz NOT NULL DEFAULT clock_timestamp(), message jsonb)', 'q_' || q);
  EXECUTE format('CREATE TABLE pgmq.%I (msg_id bigint PRIMARY KEY, read_ct int, enqueued_at timestamptz, vt timestamptz, message jsonb)', 'a_' || q); END $$;
CREATE FUNCTION pgmq.drop_queue(q text) RETURNS boolean LANGUAGE plpgsql AS $$ BEGIN EXECUTE format('DROP TABLE pgmq.%I, pgmq.%I', 'q_' || q, 'a_' || q); RETURN true; END $$;
CREATE FUNCTION pgmq.send(q text, m jsonb) RETURNS SETOF bigint LANGUAGE plpgsql AS $$ BEGIN RETURN QUERY EXECUTE format('INSERT INTO pgmq.%I (message) VALUES ($1) RETURNING msg_id', 'q_' || q) USING m; END $$;
CREATE FUNCTION pgmq.read(q text, s int, n int) RETURNS TABLE (msg_id bigint, read_ct int, enqueued_at timestamptz, vt timestamptz, message jsonb) LANGUAGE plpgsql AS $$ BEGIN
  RETURN QUERY EXECUTE format('UPDATE pgmq.%1$I t SET vt = clock_timestamp() + make_interval(secs => $1), read_ct = t.read_ct + 1 WHERE t.msg_id IN (SELECT x.msg_id FROM pgmq.%1$I x WHERE x.vt <= clock_timestamp() ORDER BY 1 LIMIT $2 FOR UPDATE SKIP LOCKED) RETURNING t.msg_id, t.read_ct, t.enqueued_at, t.vt, t.message', 'q_' || q) USING s, n; END $$;
CREATE FUNCTION pgmq.delete(q text, i bigint) RETURNS boolean LANGUAGE plpgsql AS $$ BEGIN EXECUTE format('DELETE FROM pgmq.%I WHERE msg_id = $1', 'q_' || q) USING i; RETURN true; END $$;
CREATE FUNCTION pgmq.archive(q text, i bigint) RETURNS boolean LANGUAGE plpgsql AS $$ BEGIN EXECUTE format('WITH d AS (DELETE FROM pgmq.%I WHERE msg_id = $1 RETURNING *) INSERT INTO pgmq.%I SELECT msg_id, read_ct, enqueued_at, vt, message FROM d', 'q_' || q, 'a_' || q) USING i; RETURN true; END $$;
CREATE FUNCTION pgmq.set_vt(q text, i bigint, s int) RETURNS void LANGUAGE plpgsql AS $$ BEGIN EXECUTE format('UPDATE pgmq.%I SET vt = clock_timestamp() + make_interval(secs => $2) WHERE msg_id = $1', 'q_' || q) USING i, s; END $$;
