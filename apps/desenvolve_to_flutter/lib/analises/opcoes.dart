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
    'legado': 'Convenção da planilha',
    'lucro_real': 'Lucro Real',
    'lucro_presumido': 'Lucro Presumido',
    'simples_anexo_ii': 'Simples Nacional — Anexo II',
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
