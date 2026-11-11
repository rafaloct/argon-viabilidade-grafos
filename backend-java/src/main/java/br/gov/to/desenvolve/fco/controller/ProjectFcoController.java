package br.gov.to.desenvolve.fco.controller;

import br.gov.to.desenvolve.fco.domain.ProjectEntity;
import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService;
import br.gov.to.desenvolve.fco.repository.ProjectRepository;
import br.gov.to.desenvolve.fco.service.ProjectWorkflowService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/v1/projects")
@CrossOrigin(origins = "*")
public class ProjectFcoController {

    private final ProjectWorkflowService workflowService;
    private final FcoCalculationEngineService calculationEngine;
    private final ProjectRepository projectRepository;

    public ProjectFcoController(
            ProjectWorkflowService workflowService,
            FcoCalculationEngineService calculationEngine,
            ProjectRepository projectRepository) {
        this.workflowService = workflowService;
        this.calculationEngine = calculationEngine;
        this.projectRepository = projectRepository;
    }

    @PostMapping
    public ResponseEntity<ProjectEntity> createProject(@RequestBody FcoProjectInputs inputs) {
        return ResponseEntity.ok(workflowService.createProject(inputs));
    }

    @GetMapping("/{id}")
    public ResponseEntity<ProjectEntity> getProject(@PathVariable String id) {
        return projectRepository.findById(id)
                .map(ResponseEntity::ok)
                .orElse(ResponseEntity.notFound().build());
    }

    @GetMapping
    public ResponseEntity<List<ProjectEntity>> listProjects() {
        return ResponseEntity.ok(projectRepository.findAll());
    }

    @PostMapping("/{id}/evaluate")
    public ResponseEntity<FcoCalculationResult> evaluate(
            @PathVariable String id,
            @RequestBody FcoProjectInputs inputs) throws Exception {
        return ResponseEntity.ok(workflowService.validateAndEvaluate(id, inputs));
    }

    @PostMapping("/{id}/transition")
    public ResponseEntity<ProjectEntity> transition(
            @PathVariable String id,
            @RequestParam ProjectEntity.ProjectStatus targetStatus) {
        return ResponseEntity.ok(workflowService.advanceStatus(id, targetStatus));
    }

    @PostMapping("/calculate-direct")
    public ResponseEntity<FcoCalculationResult> calculateDirect(@RequestBody FcoProjectInputs inputs) {
        return ResponseEntity.ok(calculationEngine.calculate(inputs));
    }
}
