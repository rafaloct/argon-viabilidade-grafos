-- Rollback da migration 023_operador_membership_intake.sql
DROP FUNCTION IF EXISTS viabilidade_graph.registrar_posse_projeto_criador(uuid, uuid, text);
