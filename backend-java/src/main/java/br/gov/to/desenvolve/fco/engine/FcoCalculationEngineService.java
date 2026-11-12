package br.gov.to.desenvolve.fco.engine;

import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;

/**
 * Motor Determinístico de Viabilidade Financeira FCO/FNO.
 * Implementação pura em Java 21 utilizando BigDecimal e MathContext.DECIMAL128.
 * Reproduz com precisão centavo a centavo as 249 colunas (A a IO da aba Plan1) da planilha de referência,
 * suportando a flag legacyExcelMode para compatibilidade exata com as peculiaridades históricas.
 *
 * <p><b>Escopo e fonte da verdade analítica:</b> este motor cobre os Módulos 1 a 9 do caso
 * FCO/FNO em agregação <b>anual</b> (CAPEX, financiamento, DRE, NCG, fluxo de caixa,
 * PEO/PEF e VPL) — exatamente o subconjunto exposto por {@link FcoCalculationResult}
 * e certificado pelo {@code DutyCharqueGoldenMasterTest}. A <b>fonte analítica de
 * verdade</b> da plataforma é o DAG Python ({@code src/engine.py},
 * {@code FinancialViabilityDAG.evaluate()}, via {@code POST /projects/evaluate}),
 * que emite blocos estendidos <b>não reproduzidos aqui</b>:
 * {@code cronograma_divida}, {@code cronograma_mensal_divida}, {@code capital_giro_detalhado},
 * {@code dre_detalhada}, {@code fluxo_caixa_detalhado}, {@code solvencia_bancaria},
 * {@code embalagem_detalhada}, {@code detalhamento_capex}, {@code detalhamento_pessoal},
 * {@code analise_regime_tributario}, {@code reforma_tributaria_consumo}, {@code icms_st},
 * {@code analise_estresse}, {@code trilha_auditoria} e {@code indicadores_viabilidade}
 * (TIR nominal/anual/mensal por horizonte, payback descontado). Consumidores que
 * precisarem desses blocos devem chamar a API Python; testes Java devem asserir
 * apenas o que este serviço realmente computa.</p>
 */
@Service
public class FcoCalculationEngineService {

    public static final MathContext MC = MathContext.DECIMAL128;
    public static final int YEARS = 6;

    public FcoCalculationResult calculate(FcoProjectInputs in) {
        boolean legacy = in.legacyExcelMode();

        // ---------------------------------------------------------
        // MÓDULOS 1 e 2: INVESTIMENTOS FIXOS (CAPEX) E CARTA CONSULTA
        // ---------------------------------------------------------
        BigDecimal terreno = in.terrenoRealizado(); // P11 = 18.000,00
        BigDecimal maquinas = in.maquinasEquipamentosTotal(); // P13 = 78.623,50
        BigDecimal moveis = in.moveisUtensiliosTotal(); // P14 = 8.064,00
        BigDecimal obras = in.obrasCivisTotal(); // P15 = 134.221,86

        BigDecimal subtotalFixosRealizar = maquinas.add(moveis, MC).add(obras, MC); // P16 = 220.909,36
        BigDecimal totalInvestimentosFixos = terreno.add(subtotalFixosRealizar, MC); // P17 = 238.909,36

        // ---------------------------------------------------------
        // MÓDULO 3: FINANCIAMENTO FCO E CRONOGRAMA DA DÍVIDA
        // ---------------------------------------------------------
        BigDecimal fcoObras = obras.multiply(new BigDecimal("0.80"), MC); // T3 = 107.377,488
        BigDecimal fcoMaquinas = maquinas.multiply(new BigDecimal("0.80"), MC); // T4 = 62.898,80
        BigDecimal fcoGiroAssociado = fcoObras.add(fcoMaquinas, MC).multiply(new BigDecimal("0.30"), MC); // T5 = 51.082,8864

        BigDecimal baseProjeto = fcoObras.add(fcoMaquinas, MC).add(fcoGiroAssociado, MC);
        BigDecimal projetoTotal = baseProjeto.multiply(new BigDecimal("0.02"), MC); // R6 / P19 = 4.427,183488
        BigDecimal fcoProjeto = projetoTotal.multiply(new BigDecimal("0.80"), MC); // T6 = 3.541,7467904

        BigDecimal totalFinanciadoFco = fcoObras.add(fcoMaquinas, MC).add(fcoGiroAssociado, MC).add(fcoProjeto, MC); // T7 / U7 = 224.900,9211904

        // Cronograma Ano 1 (Carência)
        BigDecimal txMesAno1 = new BigDecimal("0.00643");
        BigDecimal w3 = fcoObras.divide(BigDecimal.valueOf(2), MC).add(fcoProjeto, MC); // 57.230,4907904
        BigDecimal z3 = w3;
        BigDecimal y3 = z3.multiply(txMesAno1, MC); // 367,992056

        BigDecimal w4 = fcoObras.divide(BigDecimal.valueOf(2), MC).add(fcoMaquinas.divide(BigDecimal.valueOf(2), MC), MC); // 85.138,144
        BigDecimal z4 = z3.add(w4, MC); // 142.368,6347904
        BigDecimal y4 = legacy ? z3.multiply(txMesAno1, MC) : z4.multiply(txMesAno1, MC); // 367,992056

        BigDecimal w5 = fcoMaquinas.divide(BigDecimal.valueOf(2), MC).add(fcoGiroAssociado, MC); // 82.532,2864
        BigDecimal z5 = z4.add(w5, MC); // 224.900,9211904
        BigDecimal y5 = z4.multiply(txMesAno1, MC); // 915,430322

        BigDecimal y6 = z5.multiply(txMesAno1, MC).multiply(BigDecimal.valueOf(8), MC); // 11.568,903386
        BigDecimal jurosAno1 = y3.add(y4, MC).add(y5, MC).add(y6, MC); // 13.220,317819
        BigDecimal amortAno1 = BigDecimal.ZERO;
        BigDecimal saldoAno1 = z5; // 224.900,9211904

        // Cronograma Anos 2 a 6
        BigDecimal amortAno2 = fcoGiroAssociado; // 51.082,8864
        BigDecimal jurosAno2 = saldoAno1.multiply(new BigDecimal("0.08"), MC); // 17.992,073695
        BigDecimal saldoAno2 = saldoAno1.subtract(amortAno2, MC); // 173.818,0347904

        BigDecimal amortAnos3a6 = saldoAno2.divide(BigDecimal.valueOf(4), MC); // 43.454,5086976
        BigDecimal saldoAtual = saldoAno2;

        List<BigDecimal> amortizacaoFco = new ArrayList<>();
        List<BigDecimal> jurosFco = new ArrayList<>();

        amortizacaoFco.add(amortAno1);
        amortizacaoFco.add(amortAno2);
        jurosFco.add(jurosAno1);
        jurosFco.add(jurosAno2);

        for (int y = 3; y <= YEARS; y++) {
            BigDecimal jurosY = saldoAtual.multiply(new BigDecimal("0.08"), MC);
            jurosFco.add(jurosY);
            amortizacaoFco.add(amortAnos3a6);
            saldoAtual = saldoAtual.subtract(amortAnos3a6, MC);
        }

        // ---------------------------------------------------------
        // MÓDULOS 4, 5 e 6: CAPACIDADE, CUSTOS, RECEITAS E DRE
        // ---------------------------------------------------------
        List<BigDecimal> ramp = in.curvaOcupacaoCapacidade();
        BigDecimal capInstalada = in.capacidadeInstaladaAnualKg();
        BigDecimal pVenda = in.precoVendaPrincipalKg();
        BigDecimal pSub = in.precoVendaSubprodutoKg();
        BigDecimal coefMp = in.coefMateriaPrima();
        BigDecimal pMp = in.precoMateriaPrimaKg();
        BigDecimal coefMs = in.coefMaterialSecundario();
        BigDecimal pMs = in.precoMaterialSecundarioKg();

        // Parâmetros fixos de pessoal
        BigDecimal modAnual = new BigDecimal("170.00").multiply(BigDecimal.valueOf(10))
                .add(new BigDecimal("600.00"))
                .multiply(BigDecimal.valueOf(13), MC); // 29.900,00
        BigDecimal encargosMod = modAnual.multiply(new BigDecimal("0.60"), MC); // 17.940,00

        BigDecimal moiAnual = new BigDecimal("150.00").add(new BigDecimal("112.00"))
                .multiply(BigDecimal.valueOf(13), MC); // 3.406,00
        BigDecimal encargosMoi = moiAnual.multiply(new BigDecimal("0.60"), MC); // 2.043,60

        // Custos indiretos fixos
        BigDecimal manutencao = totalInvestimentosFixos.multiply(new BigDecimal("0.005"), MC); // 1.194,5468
        BigDecimal seguros = obras.multiply(new BigDecimal("0.0035"), MC)
                .add(maquinas.multiply(new BigDecimal("0.01"), MC), MC); // 1.256,01151
        BigDecimal depreciacao = moveis.multiply(new BigDecimal("0.10"), MC)
                .add(obras.multiply(new BigDecimal("0.04"), MC), MC)
                .add(maquinas.multiply(new BigDecimal("0.10"), MC), MC); // 14.037,6244
        BigDecimal transporte = new BigDecimal("500.00").multiply(BigDecimal.valueOf(12), MC); // 6.000,00

        List<BigDecimal> rob = new ArrayList<>();
        List<BigDecimal> custoMpList = new ArrayList<>();
        List<BigDecimal> custoMsList = new ArrayList<>();
        List<BigDecimal> custoEmbList = new ArrayList<>();
        List<BigDecimal> custoEnergiaList = new ArrayList<>();
        List<BigDecimal> outrosIndiretosList = new ArrayList<>();
        List<BigDecimal> cpvList = new ArrayList<>();
        List<BigDecimal> deducoesList = new ArrayList<>();
        List<BigDecimal> icmsRecolherList = new ArrayList<>();
        List<BigDecimal> rolList = new ArrayList<>();
        List<BigDecimal> lucroBrutoList = new ArrayList<>();
        List<BigDecimal> despComList = new ArrayList<>();
        List<BigDecimal> despAdmList = new ArrayList<>();
        List<BigDecimal> despFinList = new ArrayList<>();
        List<BigDecimal> despOperList = new ArrayList<>();
        List<BigDecimal> lolList = new ArrayList<>();
        List<BigDecimal> csllList = new ArrayList<>();
        List<BigDecimal> lairList = new ArrayList<>();
        List<BigDecimal> irpjList = new ArrayList<>();
        List<BigDecimal> lucroLiquidoList = new ArrayList<>();

        for (int i = 0; i < YEARS; i++) {
            BigDecimal occ = ramp.get(i);
            BigDecimal prodKg = capInstalada.multiply(occ, MC);

            // Receitas
            BigDecimal recCharque = prodKg.multiply(pVenda, MC);
            BigDecimal recOssos = prodKg.multiply(coefMp.subtract(BigDecimal.ONE, MC), MC).multiply(pSub, MC);
            BigDecimal robAno = recCharque.add(recOssos, MC);
            rob.add(robAno);

            // Custos Diretos
            BigDecimal cMp = prodKg.multiply(coefMp, MC).multiply(pMp, MC);
            BigDecimal cMs = prodKg.multiply(coefMs, MC).multiply(pMs, MC);
            custoMpList.add(cMp);
            custoMsList.add(cMs);

            BigDecimal g1 = prodKg.multiply(new BigDecimal("0.70"), MC).divide(BigDecimal.valueOf(30), MC).multiply(new BigDecimal("0.98"), MC);
            BigDecimal g2 = prodKg.multiply(new BigDecimal("0.30"), MC).multiply(new BigDecimal("0.12"), MC);
            BigDecimal g3 = prodKg.divide(BigDecimal.valueOf(30), MC).multiply(new BigDecimal("1.50"), MC);
            BigDecimal cEmb = g1.add(g2, MC).add(g3, MC);
            custoEmbList.add(cEmb);

            // Energia
            BigDecimal baseKwh = (legacy && i == 0) ? new BigDecimal("57439.0") : new BigDecimal("57440.0");
            BigDecimal consumoKwh = baseKwh.multiply(occ, MC);
            BigDecimal cEnergia = consumoKwh.multiply(new BigDecimal("0.05236"), MC).multiply(new BigDecimal("1.33"), MC);
            custoEnergiaList.add(cEnergia);

            // Outros Indiretos (1% da soma)
            BigDecimal subIndiretos = moiAnual.add(encargosMoi, MC).add(cEnergia, MC)
                    .add(manutencao, MC).add(seguros, MC).add(depreciacao, MC).add(transporte, MC);
            BigDecimal outrosInd = subIndiretos.multiply(new BigDecimal("0.01"), MC);
            outrosIndiretosList.add(outrosInd);

            // CPV Total
            BigDecimal cpvAno = cMp.add(cMs, MC).add(cEmb, MC).add(modAnual, MC).add(encargosMod, MC)
                    .add(moiAnual, MC).add(encargosMoi, MC).add(cEnergia, MC).add(manutencao, MC)
                    .add(seguros, MC).add(depreciacao, MC).add(transporte, MC).add(outrosInd, MC);
            cpvList.add(cpvAno);

            // Tributação / Deduções
            BigDecimal icmsDebito = robAno.multiply(new BigDecimal("0.17"), MC);
            BigDecimal baseCreditoIcms = cMp.add(cMs, MC).add(cEmb, MC).add(cEnergia, MC);
            BigDecimal icmsCredito = baseCreditoIcms.multiply(new BigDecimal("0.17"), MC);
            BigDecimal icmsRecolher = icmsDebito.subtract(icmsCredito, MC);
            icmsRecolherList.add(icmsRecolher);

            BigDecimal pisFinsocial = robAno.multiply(new BigDecimal("0.0265"), MC);
            BigDecimal deducoesAno = icmsRecolher.add(pisFinsocial, MC);
            deducoesList.add(deducoesAno);

            BigDecimal rolAno = robAno.subtract(deducoesAno, MC);
            rolList.add(rolAno);

            BigDecimal lbAno = rolAno.subtract(cpvAno, MC);
            lucroBrutoList.add(lbAno);

            // Despesas Operacionais
            BigDecimal dCom = robAno.multiply(new BigDecimal("0.015"), MC);
            BigDecimal dAdm = new BigDecimal("28800.00").add(robAno.multiply(new BigDecimal("0.03"), MC), MC);
            BigDecimal dFin = jurosFco.get(i).add(new BigDecimal("0.005").multiply(robAno.multiply(new BigDecimal("0.30"), MC), MC), MC);
            BigDecimal dOper = dCom.add(dAdm, MC).add(dFin, MC);

            despComList.add(dCom);
            despAdmList.add(dAdm);
            despFinList.add(dFin);
            despOperList.add(dOper);

            BigDecimal lolAno = lbAno.subtract(dOper, MC);
            lolList.add(lolAno);

            BigDecimal csllAno = lolAno.multiply(new BigDecimal("0.0909"), MC);
            csllList.add(csllAno);

            BigDecimal lairAno = lolAno.subtract(csllAno, MC);
            lairList.add(lairAno);

            BigDecimal irpjAno = (lairAno.compareTo(new BigDecimal("179999.99")) > 0)
                    ? lairAno.multiply(new BigDecimal("0.30"), MC)
                    : lairAno.multiply(new BigDecimal("0.25"), MC);
            irpjList.add(irpjAno);

            BigDecimal llAno = lairAno.subtract(irpjAno, MC);
            lucroLiquidoList.add(llAno);
        }

        // ---------------------------------------------------------
        // MÓDULO 7: NECESSIDADES DE CAPITAL DE GIRO (NCG)
        // ---------------------------------------------------------
        BigDecimal d360 = new BigDecimal("360.0");
        List<BigDecimal> totalNecList = new ArrayList<>();
        List<BigDecimal> totalRecList = new ArrayList<>();
        List<BigDecimal> capGiroProprioList = new ArrayList<>();
        List<BigDecimal> varNcgList = new ArrayList<>();

        for (int i = 0; i < YEARS; i++) {
            BigDecimal cpv = cpvList.get(i);
            BigDecimal dCom = despComList.get(i);
            BigDecimal dAdm = despAdmList.get(i);
            BigDecimal robAno = rob.get(i);
            BigDecimal cMp = custoMpList.get(i);
            BigDecimal cMs = custoMsList.get(i);
            BigDecimal cEmb = custoEmbList.get(i);
            BigDecimal cEnergia = custoEnergiaList.get(i);
            BigDecimal icmsRec = icmsRecolherList.get(i);

            // Necessidades
            BigDecimal cxMin = cpv.add(dCom, MC).add(dAdm, MC).subtract(depreciacao, MC)
                    .divide(d360, MC).multiply(BigDecimal.valueOf(5), MC);

            BigDecimal finVendas;
            if (legacy) {
                // =(DU*0,3*20)/360 onde DU é a célula de vendas a prazo (30% da ROB)
                finVendas = robAno.multiply(new BigDecimal("0.30"), MC).multiply(new BigDecimal("0.30"), MC)
                        .multiply(BigDecimal.valueOf(20), MC).divide(d360, MC);
            } else {
                finVendas = robAno.multiply(new BigDecimal("0.30"), MC)
                        .multiply(BigDecimal.valueOf(20), MC).divide(d360, MC);
            }

            BigDecimal estMp = cMp.multiply(BigDecimal.valueOf(15), MC).divide(d360, MC);
            BigDecimal estMsEmb = cMs.add(cEmb, MC).multiply(BigDecimal.valueOf(15), MC).divide(d360, MC);
            BigDecimal estPa = cpv.subtract(depreciacao, MC).multiply(BigDecimal.valueOf(15), MC).divide(d360, MC);

            BigDecimal totalNec = cxMin.add(finVendas, MC).add(estMp, MC).add(estMsEmb, MC).add(estPa, MC);
            totalNecList.add(totalNec);

            // Recursos
            BigDecimal credForn = cMp.add(cMs, MC).add(cEnergia, MC).add(manutencao, MC)
                    .multiply(BigDecimal.valueOf(10), MC).divide(d360, MC);
            BigDecimal descDup = robAno.multiply(new BigDecimal("0.70"), MC)
                    .multiply(BigDecimal.valueOf(5), MC).divide(d360, MC);
            BigDecimal impRec = icmsRec.multiply(BigDecimal.valueOf(15), MC).divide(d360, MC);
            BigDecimal fcoGiro = (i == 0) ? fcoGiroAssociado : BigDecimal.ZERO;

            BigDecimal totalRec = credForn.add(descDup, MC).add(impRec, MC).add(fcoGiro, MC);
            totalRecList.add(totalRec);

            BigDecimal capGiroProp = totalNec.subtract(totalRec, MC);
            capGiroProprioList.add(capGiroProp);

            if (i == 0) {
                varNcgList.add(capGiroProp);
            } else {
                BigDecimal varNcg = capGiroProp.subtract(capGiroProprioList.get(i - 1), MC)
                        .subtract((i == 1 ? fcoGiroAssociado : BigDecimal.ZERO), MC);
                varNcgList.add(varNcg);
            }
        }

        // Totais de Investimento e Carta Consulta (P18, P19, P20)
        BigDecimal capitalGiroTotalEmpreendimento = varNcgList.get(0).add(fcoGiroAssociado, MC); // P18 = 108.375,926333
        BigDecimal totalInvestimentos = totalInvestimentosFixos.add(capitalGiroTotalEmpreendimento, MC).add(projetoTotal, MC); // P20 = 351.712,469821

        BigDecimal bensServicosCarta = maquinas.add(obras, MC).add(moveis, MC).add(projetoTotal, MC); // E44 = 225.336,543488
        BigDecimal totalCartaConsulta = bensServicosCarta.add(fcoGiroAssociado, MC); // E58 = 276.419,429888

        // Quadro Usos e Fontes (V16:Z31)
        BigDecimal usosRealizadosX26 = terreno.add(projetoTotal.multiply(new BigDecimal("0.20"), MC), MC); // 18.885,436698
        BigDecimal usosRealizarAno1Y26 = subtotalFixosRealizar.add(totalNecList.get(0), MC).add(fcoProjeto, MC); // 401.475,548137
        BigDecimal totalGeralUsos = totalInvestimentosFixos.add(totalNecList.get(0), MC).add(projetoTotal, MC); // 420.360,984834

        BigDecimal recTerceirosGiroAno1 = totalRecList.get(0).subtract(fcoGiroAssociado, MC); // Y30 = 68.648,515013
        BigDecimal recursosPropriosTotal = totalGeralUsos.subtract(totalFinanciadoFco, MC).subtract(recTerceirosGiroAno1, MC); // Z29 = 126.811,548631

        // ---------------------------------------------------------
        // MÓDULO 8: FLUXO DE CAIXA E PONTO DE EQUILÍBRIO
        // ---------------------------------------------------------
        List<BigDecimal> autogeracaoList = new ArrayList<>();
        List<BigDecimal> saldoLiqList = new ArrayList<>();
        List<BigDecimal> saldoAcumList = new ArrayList<>();
        BigDecimal acumulado = BigDecimal.ZERO;

        for (int i = 0; i < YEARS; i++) {
            BigDecimal ll = lucroLiquidoList.get(i);
            BigDecimal ir = irpjList.get(i);
            BigDecimal autogeracao = ll.add(depreciacao, MC).add(ir, MC);
            autogeracaoList.add(autogeracao);

            BigDecimal totRec = autogeracao;
            if (i == 0) {
                totRec = totRec.add(totalFinanciadoFco.subtract(fcoGiroAssociado, MC), MC).add(recursosPropriosTotal, MC);
            }

            BigDecimal totPag = amortizacaoFco.get(i);
            if (i == 0) {
                totPag = totPag.add(totalInvestimentosFixos, MC).add(projetoTotal, MC).add(varNcgList.get(0), MC);
            } else {
                totPag = totPag.add(irpjList.get(i - 1), MC);
                BigDecimal varPosNcg = varNcgList.get(i).compareTo(BigDecimal.ZERO) > 0 ? varNcgList.get(i) : BigDecimal.ZERO;
                totPag = totPag.add(varPosNcg, MC);
            }

            BigDecimal saldoLiq = totRec.subtract(totPag, MC);
            saldoLiqList.add(saldoLiq);
            acumulado = acumulado.add(saldoLiq, MC);
            saldoAcumList.add(acumulado);
        }

        // Ponto de Equilíbrio
        BigDecimal custosFixosTotal = transporte.add(modAnual).add(moiAnual).add(encargosMod)
                .add(encargosMoi).add(manutencao).add(seguros).add(depreciacao); // 75.777,78271

        List<BigDecimal> margemContrList = new ArrayList<>();
        List<BigDecimal> custosFixosList = new ArrayList<>();
        List<BigDecimal> peoReaisList = new ArrayList<>();
        List<BigDecimal> pefReaisList = new ArrayList<>();

        for (int i = 0; i < YEARS; i++) {
            BigDecimal robAno = rob.get(i);
            BigDecimal ded = deducoesList.get(i);
            BigDecimal cMp = custoMpList.get(i);
            BigDecimal cMs = custoMsList.get(i);
            BigDecimal cEnergia = custoEnergiaList.get(i);

            // Anomalia histórica em GV9/GX9
            BigDecimal cEmb;
            if (legacy && i == 2) {
                cEmb = custoEmbList.get(3); // Ano 3 pega Embalagens do Ano 4
            } else if (legacy && i == 3) {
                cEmb = custoEmbList.get(4); // Ano 4 pega Embalagens do Ano 5
            } else {
                cEmb = custoEmbList.get(i);
            }

            BigDecimal dOper = despOperList.get(i);
            BigDecimal outrosInd = outrosIndiretosList.get(i);

            BigDecimal custosVar = ded.add(cMp, MC).add(cMs, MC).add(cEnergia, MC).add(cEmb, MC).add(dOper, MC).add(outrosInd, MC);
            BigDecimal mgContr = robAno.subtract(custosVar, MC);
            margemContrList.add(mgContr);
            custosFixosList.add(custosFixosTotal);

            BigDecimal peoIndice = custosFixosTotal.divide(mgContr, MC);
            BigDecimal peoReais = peoIndice.multiply(robAno, MC);
            peoReaisList.add(peoReais);

            BigDecimal pefIndice = custosFixosTotal.add(amortizacaoFco.get(i), MC).divide(mgContr, MC);
            BigDecimal pefRobBase = (legacy && i == 1) ? rob.get(0) : robAno; // Anomalia HU12 no Ano 2
            BigDecimal pefReais = pefIndice.multiply(pefRobBase, MC);
            pefReaisList.add(pefReais);
        }

        // ---------------------------------------------------------
        // MÓDULO 9: RETORNO E VPL
        // ---------------------------------------------------------
        BigDecimal tma = in.taxaDescontoTma();
        BigDecimal umMaisTma = BigDecimal.ONE.add(tma, MC);

        BigDecimal fluxoAno0 = totalInvestimentos.negate();
        List<BigDecimal> fluxosDescList = new ArrayList<>();
        BigDecimal vplSomaFluxos = BigDecimal.ZERO;

        for (int i = 0; i < YEARS; i++) {
            int t = i + 1;
            BigDecimal fator = umMaisTma.pow(t, MC);
            BigDecimal fcDesc = saldoLiqList.get(i).divide(fator, MC);
            fluxosDescList.add(fcDesc);
            vplSomaFluxos = vplSomaFluxos.add(fcDesc, MC);
        }

        BigDecimal vplLiquido = vplSomaFluxos.add(fluxoAno0, MC);

        return new FcoCalculationResult(
            legacy,
            totalInvestimentosFixos,
            capitalGiroTotalEmpreendimento,
            projetoTotal,
            totalInvestimentos,
            bensServicosCarta,
            totalCartaConsulta,
            totalFinanciadoFco,
            recursosPropriosTotal,
            recTerceirosGiroAno1,
            rob,
            deducoesList,
            rolList,
            cpvList,
            lucroBrutoList,
            despOperList,
            lolList,
            csllList,
            lairList,
            irpjList,
            lucroLiquidoList,
            totalNecList,
            totalRecList,
            capGiroProprioList,
            varNcgList,
            autogeracaoList,
            amortizacaoFco,
            jurosFco,
            saldoLiqList,
            saldoAcumList,
            margemContrList,
            custosFixosList,
            peoReaisList,
            pefReaisList,
            fluxoAno0,
            fluxosDescList,
            vplSomaFluxos,
            vplLiquido
        );
    }
}
