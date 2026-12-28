/// Opções das listas, com os mesmos códigos da interface anterior.
library;

const opcoesCampo = <String, Map<String, String>>{
  'setor': {
    'INDUSTRIA': 'Indústria / Agroindústria',
    'AGROPECUARIA': 'Agropecuária',
    'COMERCIO': 'Comércio',
    'SERVICOS': 'Serviços',
    'INOVACAO_CTI': 'Inovação e C&T',
  },
  'vetor2045': {
    'TO2045_DIVERSIFICACAO_SOFISTICACAO':
        'Diversificação e Sofisticação Econômica (Vetor Central)',
    'TO2045_AGREGACAO_VALOR_REGIONAL':
        'Agroindústria 4.0 e Arranjos Produtivos Locais',
    'TO2045_SUSTENTABILIDADE_TRANSICAO':
        'Sustentabilidade, Bioeconomia e Transição Energética',
    'TO1993_EIXO_VERTICAL_LOGISTICA':
        'Corredor Logístico Intermodal FNS (Norte-Sul / Itaqui)',
    'TO1993_EIXO_HORIZONTAL_AGROINDUSTRIA':
        'Verticalização Agropecuária e Geração de Emprego (+70%)',
    'TO1993_DESCENTRALIZACAO_REGIONAL':
        'Interiorização, Cidades Médias e Equilíbrio Regional',
  },
  'programaFomento': {
    'FNO': 'FNO — Banco da Amazônia (Norte/TO)',
    'FCO': 'FCO — Banco do Brasil (Centro-Oeste)',
    'FNE': 'FNE — Banco do Nordeste (Nordeste)',
    'PRONAMPE': 'Pronampe — Lei nº 13.999/2020',
  },
  'regimeTributario': {
    'simples_anexo_ii': 'Simples Nacional, Anexo II (indústria)',
    'lucro_presumido': 'Lucro Presumido',
    'lucro_real': 'Lucro Real',
    'legado': 'Convenção da planilha de origem',
  },
  'regimeConsumo': {
    'legado': 'Atual — ICMS + PIS/COFINS',
    'iva_dual': 'Reforma — IBS + CBS (cenário 2033)',
    'iva_dual_transicao': 'Reforma — transição 2026→2033 (ano a ano)',
  },
  'produtoCestaBasica': {
    'auto': 'Automático (pelo produto)',
    'sim': 'Sim — alíquota zero',
    'nao': 'Não — IVA referência',
  },
  'metodoTma': {
    'fixo': 'TMA fixa — 12% a.a.',
    'wacc': 'WACC — custo médio ponderado',
    'selic': 'Selic BCB + prêmio de risco',
  },
  'proLaboreClassificacao': {
    'variavel': 'Variável (na margem de contribuição)',
    'fixo': 'Fixo (custo fixo — ponto de equilíbrio)',
  },
  'socioTipoImovel': {
    '': 'Não informado',
    'rural': 'Rural',
    'urbano': 'Urbano',
  },
  'socioPossuiCar': {'': 'Não sei', 'sim': 'Sim', 'nao': 'Não'},
  'socioEmbargos': {'': 'Não sei', 'sim': 'Sim', 'nao': 'Não'},
  'socioLicenca': {'': 'Não sei', 'sim': 'Sim', 'nao': 'Não'},
};

/// Para quem cada regime costuma servir. Sem recomendar: quem decide é a
/// pessoa. Mesmas frases de `src/regimes.py` e da tela da equipe.
const regimeParaQuem = {
  'simples_anexo_ii':
      'Costuma servir à empresa que vende até R\$ 4,8 milhões por ano. '
      'É um imposto só, sobre a venda.',
  'lucro_presumido':
      'Costuma servir à empresa que vende até R\$ 78 milhões por ano e '
      'tem margem alta. O imposto é sobre a venda, mesmo no prejuízo.',
  'lucro_real':
      'Costuma servir a quem tem margem baixa ou anos de prejuízo. O '
      'imposto é sobre o lucro. Acima de R\$ 78 milhões por ano, é '
      'obrigatório.',
  'legado':
      'Não é um regime da lei. Serve só para conferir com a planilha '
      'antiga.',
};
