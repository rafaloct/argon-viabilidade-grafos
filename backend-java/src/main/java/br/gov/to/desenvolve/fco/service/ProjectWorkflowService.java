package br.gov.to.desenvolve.fco.service;

import br.gov.to.desenvolve.fco.client.PythonAnalyticsClient;
import br.gov.to.desenvolve.fco.domain.ProjectEntity;
import br.gov.to.desenvolve.fco.domain.ProjectEntity.ProjectStatus;
import br.gov.to.desenvolve.fco.domain.ProjectSubmissionEntity;
import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService;
import br.gov.to.desenvolve.fco.repository.ProjectRepository;
import br.gov.to.desenvolve.fco.repository.ProjectSubmissionRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.UUID;

@Service
public class ProjectWorkflowService {

    private final ProjectRepository projectRepository;
    private final ProjectSubmissionRepository submissionRepository;
    private final FcoCalculationEngineService calculationEngine;
    private final PythonAnalyticsClient pythonClient;
    private final ObjectMapper objectMapper;

    public ProjectWorkflowService(
            ProjectRepository projectRepository,
            ProjectSubmissionRepository submissionRepository,
            FcoCalculationEngineService calculationEngine,
            PythonAnalyticsClient pythonClient,
            ObjectMapper objectMapper) {
        this.projectRepository = projectRepository;
        this.submissionRepository = submissionRepository;
        this.calculationEngine = calculationEngine;
        this.pythonClient = pythonClient;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public ProjectEntity createProject(FcoProjectInputs inputs) {
        ProjectEntity p = new ProjectEntity();
        p.setProponenteRazaoSocial(inputs.proponenteRazaoSocial());
        p.setCnpjCpf(inputs.cnpjCpf());
        p.setMunicipio(inputs.municipio());
        p.setUf(inputs.uf());
        p.setSetor(inputs.setor());
        p.setLegacyExcelMode(inputs.legacyExcelMode());
        p.setStatus(ProjectStatus.DRAFT);
        return projectRepository.save(p);
    }

    @Transactional
    public FcoCalculationResult validateAndEvaluate(String projectId, FcoProjectInputs inputs) throws Exception {
        ProjectEntity p = projectRepository.findById(projectId)
                .orElseThrow(() -> new IllegalArgumentException("Projeto não encontrado: " + projectId));

        FcoCalculationResult result = calculationEngine.calculate(inputs);

        p.setStatus(ProjectStatus.VALIDATED);
        p.setUpdatedAt(Instant.now());
        projectRepository.save(p);

        // Cria snapshot imutável em JSONB da memória de cálculo
        int proximaVersao = submissionRepository.findByProjectIdOrderByNumeroVersaoDesc(projectId).size() + 1;
        ProjectSubmissionEntity sub = new ProjectSubmissionEntity();
        sub.setProject(p);
        sub.setNumeroVersao(proximaVersao);
        sub.setSnapshotJsonb(objectMapper.writeValueAsString(result));
        sub.setStatusSubmissao("VALIDATED");
        submissionRepository.save(sub);

        return result;
    }

    @Transactional
    public ProjectEntity advanceStatus(String projectId, ProjectStatus targetStatus) {
        ProjectEntity p = projectRepository.findById(projectId)
                .orElseThrow(() -> new IllegalArgumentException("Projeto não encontrado: " + projectId));

        // Validação da máquina de estados
        switch (targetStatus) {
            case VALIDATED -> {
                if (p.getStatus() != ProjectStatus.DRAFT) {
                    throw new IllegalStateException("Só é possível validar a partir de DRAFT.");
                }
            }
            case CARTA_CONSULTA_READY -> {
                if (p.getStatus() != ProjectStatus.VALIDATED) {
                    throw new IllegalStateException("Necessário validar cálculos antes de emitir Carta Consulta.");
                }
            }
            case SUBMITTED -> {
                if (p.getStatus() != ProjectStatus.CARTA_CONSULTA_READY && p.getStatus() != ProjectStatus.VALIDATED) {
                    throw new IllegalStateException("Projeto deve estar pronto para submissão.");
                }
            }
            case APPROVED, REJECTED -> {
                if (p.getStatus() != ProjectStatus.SUBMITTED) {
                    throw new IllegalStateException("Apenas projetos submetidos ao banco podem ser aprovados ou rejeitados.");
                }
            }
            default -> {}
        }

        p.setStatus(targetStatus);
        p.setUpdatedAt(Instant.now());
        return projectRepository.save(p);
    }
}
