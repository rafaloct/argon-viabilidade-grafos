package br.gov.to.desenvolve.fco.repository;

import br.gov.to.desenvolve.fco.domain.ProjectSubmissionEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface ProjectSubmissionRepository extends JpaRepository<ProjectSubmissionEntity, String> {
    List<ProjectSubmissionEntity> findByProjectIdOrderByNumeroVersaoDesc(String projectId);
}
