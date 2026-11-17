#!/usr/bin/env bash
# ==============================================================================
# Provisionamento Governado AWS (Orçamento US$ 200) — Desenvolve TO (Tocantins 2045)
# Região selecionada: sa-east-1 (São Paulo) | Perfil: desenvolveto-aws
# ==============================================================================
set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"
PROFILE="${AWS_PROFILE:-desenvolveto-aws}"
REGION="${AWS_REGION:-sa-east-1}"
STACK_NAME="${STACK_NAME:-desenvolveto-governance-sa-east-1}"
TEMPLATE_FILE="infra/aws/cloudformation-desenvolveto-sa-east-1.yaml"
ALERT_EMAIL="${ALERT_EMAIL:-apoio@ipexdesenvolvimento.cloud}"

echo "======================================================================"
echo "1. Verificando identidade e sessão AWS (profile=${PROFILE}, region=${REGION})"
echo "======================================================================"
if ! aws sts get-caller-identity --profile "${PROFILE}" --region "${REGION}"; then
  echo ""
  echo "SESSÃO NÃO AUTENTICADA. Execute primeiro no terminal:"
  echo "  aws login --region ${REGION} --profile ${PROFILE} --remote"
  exit 1
fi

echo ""
echo "======================================================================"
echo "2. Verificando plano da conta/projeto AWS (Free Tier / US$ 200 Credits)"
echo "======================================================================"
aws freetier get-account-plan-state --profile "${PROFILE}" --region us-east-1 || true

echo ""
echo "======================================================================"
echo "3. Implantando Stack CloudFormation (${STACK_NAME}) em ${REGION}"
echo "   - Bucket S3 Cofre de Dossiês e Anexos Obrigatórios (AES256 + Versioning)"
echo "   - Amazon Bedrock Guardrail (LGPD PII + Lei de Ferro DAG)"
echo "   - AWS Budgets (Teto US$ 200,00 com alertas em 50%, 80% e 95%)"
echo "======================================================================"
aws cloudformation deploy \
  --profile "${PROFILE}" \
  --region "${REGION}" \
  --stack-name "${STACK_NAME}" \
  --template-file "${TEMPLATE_FILE}" \
  --parameter-overrides \
    ProjectEnvironment=prod \
    AlertEmail="${ALERT_EMAIL}" \
    MonthlyBudgetLimitUSD=200 \
  --no-fail-on-empty-changeset

echo ""
echo "======================================================================"
echo "4. Variáveis prontas para o painel Dokploy (desenvolveto-prod)"
echo "======================================================================"
BUCKET_OUT=$(aws cloudformation describe-stacks --profile "${PROFILE}" --region "${REGION}" --stack-name "${STACK_NAME}" --query "Stacks[0].Outputs[?OutputKey=='DossieVaultBucketName'].OutputValue" --output text)
GUARDRAIL_OUT=$(aws cloudformation describe-stacks --profile "${PROFILE}" --region "${REGION}" --stack-name "${STACK_NAME}" --query "Stacks[0].Outputs[?OutputKey=='BedrockGuardrailId'].OutputValue" --output text)

cat <<EOF
AWS_BEDROCK_ENABLED=true
AWS_REGION=${REGION}
AWS_BEDROCK_MODEL_ID=mistral.mistral-large-3-675b-instruct
AWS_BEDROCK_FALLBACK_MODELS=deepseek.v3.2,qwen.qwen3-vl-235b-a22b,global.anthropic.claude-sonnet-4-6
AWS_BEDROCK_GUARDRAIL_ID=${GUARDRAIL_OUT}
AWS_TEXTRACT_ENABLED=true
AWS_S3_DOSSIE_BUCKET=${BUCKET_OUT}
AWS_PROJECT_BUDGET_USD=200.0
EOF
