package br.gov.to.desenvolve.fco.domain;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "project_submissions", schema = "fco_core")
public class ProjectSubmissionEntity {

    @Id
    @Column(length = 36)
    private String id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "project_id", nullable = false)
    private ProjectEntity project;

    @Column(name = "numero_versao", nullable = false)
    private int numeroVersao;

    @Column(name = "snapshot_jsonb", nullable = false, columnDefinition = "TEXT")
    private String snapshotJsonb;

    @Column(name = "status_submissao", nullable = false, length = 30)
    private String statusSubmissao = "VALIDATED";

    @Column(name = "protocolo_bancario", length = 100)
    private String protocoloBancario;

    @Column(name = "relatorio_pdf_s3_url", length = 500)
    private String relatorioPdfS3Url;

    @Column(name = "planilha_xlsx_s3_url", length = 500)
    private String planilhaXlsxS3Url;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt = Instant.now();

    public ProjectSubmissionEntity() {
        this.id = UUID.randomUUID().toString();
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public ProjectEntity getProject() { return project; }
    public void setProject(ProjectEntity project) { this.project = project; }
    public int getNumeroVersao() { return numeroVersao; }
    public void setNumeroVersao(int numeroVersao) { this.numeroVersao = numeroVersao; }
    public String getSnapshotJsonb() { return snapshotJsonb; }
    public void setSnapshotJsonb(String snapshotJsonb) { this.snapshotJsonb = snapshotJsonb; }
    public String getStatusSubmissao() { return statusSubmissao; }
    public void setStatusSubmissao(String statusSubmissao) { this.statusSubmissao = statusSubmissao; }
    public String getProtocoloBancario() { return protocoloBancario; }
    public void setProtocoloBancario(String protocoloBancario) { this.protocoloBancario = protocoloBancario; }
    public String getRelatorioPdfS3Url() { return relatorioPdfS3Url; }
    public void setRelatorioPdfS3Url(String relatorioPdfS3Url) { this.relatorioPdfS3Url = relatorioPdfS3Url; }
    public String getPlanilhaXlsxS3Url() { return planilhaXlsxS3Url; }
    public void setPlanilhaXlsxS3Url(String planilhaXlsxS3Url) { this.planilhaXlsxS3Url = planilhaXlsxS3Url; }
    public Instant getCreatedAt() { return createdAt; }
}
