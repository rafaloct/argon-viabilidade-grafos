package br.gov.to.desenvolve.fco.repository;

import br.gov.to.desenvolve.fco.domain.ProjectEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface ProjectRepository extends JpaRepository<ProjectEntity, String> {
    List<ProjectEntity> findByStatus(ProjectEntity.ProjectStatus status);
    List<ProjectEntity> findByMunicipioIgnoreCase(String municipio);
}
