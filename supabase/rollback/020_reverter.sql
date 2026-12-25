-- Reverte a 020 removendo as duas tabelas, SÓ se estiverem vazias.
-- Com qualquer proposta gravada, para com erro e não apaga nada.
BEGIN;
LOCK TABLE viabilidade_graph.proposals, viabilidade_graph.proposal_documents IN ACCESS EXCLUSIVE MODE;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM viabilidade_graph.proposals)
     OR EXISTS (SELECT 1 FROM viabilidade_graph.proposal_documents) THEN
    RAISE EXCEPTION 'Há propostas gravadas: reversão cancelada, nada foi apagado.';
  END IF;
END $$;
DROP TABLE viabilidade_graph.proposal_documents;
DROP TABLE viabilidade_graph.proposals;
COMMIT;
