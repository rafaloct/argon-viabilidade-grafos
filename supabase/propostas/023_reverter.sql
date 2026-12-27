-- Desfaz a proposta 023. Recusa se houver dado: exporte antes.
-- A extensão postgis fica: outro objeto pode ter passado a usá-la.
BEGIN;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM fontes_publicas.coleta) OR EXISTS (SELECT 1 FROM fontes_publicas.fonte) THEN
    RAISE EXCEPTION 'fontes_publicas tem dados. Exporte (pg_dump -n fontes_publicas) e esvazie antes de reverter.';
  END IF;
END $$;
DROP VIEW fontes_publicas.vigente;
DROP TABLE fontes_publicas.feicao, fontes_publicas.coleta, fontes_publicas.fonte;
DROP SCHEMA fontes_publicas;  -- sem CASCADE: falha se alguém criou algo a mais
COMMIT;
