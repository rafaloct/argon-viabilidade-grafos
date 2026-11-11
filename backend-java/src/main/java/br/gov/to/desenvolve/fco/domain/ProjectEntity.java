package br.gov.to.desenvolve.fco.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "projects", schema = "fco_core")
public class ProjectEntity {

    @Id
    @Column(length = 36)
    private String id;

    @Column(name = "proponente_razao_social", nullable = false)
    private String proponenteRazaoSocial;

    @Column(name = "cnpj_cpf", nullable = false, length = 20)
    private String cnpjCpf;

    @Column(nullable = false, length = 100)
    private String municipio;

    @Column(nullable = false, length = 2)
    private String uf = "TO";

    @Column(nullable = false, length = 50)
    private String setor = "INDUSTRIA";

    @Column(name = "programa_fomento", nullable = false, length = 50)
    private String programaFomento = "FCO_EMPRESARIAL";

    @Column(name = "horizonte_anos", nullable = false)
    private int horizonteAnos = 6;

    @Column(name = "tma_anual", nullable = false, precision = 6, scale = 4)
    private BigDecimal tmaAnual = new BigDecimal("0.1200");

    @Column(name = "legacy_excel_mode", nullable = false)
    private boolean legacyExcelMode = true;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 30)
    private ProjectStatus status = ProjectStatus.DRAFT;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt = Instant.now();

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt = Instant.now();

    public ProjectEntity() {
        this.id = UUID.randomUUID().toString();
    }

    public enum ProjectStatus {
        DRAFT,
        VALIDATED,
        CARTA_CONSULTA_READY,
        SUBMITTED,
        APPROVED,
        REJECTED
    }

    // Getters and Setters
    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getProponenteRazaoSocial() { return proponenteRazaoSocial; }
    public void setProponenteRazaoSocial(String proponenteRazaoSocial) { this.proponenteRazaoSocial = proponenteRazaoSocial; }
    public String getCnpjCpf() { return cnpjCpf; }
    public void setCnpjCpf(String cnpjCpf) { this.cnpjCpf = cnpjCpf; }
    public String getMunicipio() { return municipio; }
    public void setMunicipio(String municipio) { this.municipio = municipio; }
    public String getUf() { return uf; }
    public void setUf(String uf) { this.uf = uf; }
    public String getSetor() { return setor; }
    public void setSetor(String setor) { this.setor = setor; }
    public String getProgramaFomento() { return programaFomento; }
    public void setProgramaFomento(String programaFomento) { this.programaFomento = programaFomento; }
    public int getHorizonteAnos() { return horizonteAnos; }
    public void setHorizonteAnos(int horizonteAnos) { this.horizonteAnos = horizonteAnos; }
    public BigDecimal getTmaAnual() { return tmaAnual; }
    public void setTmaAnual(BigDecimal tmaAnual) { this.tmaAnual = tmaAnual; }
    public boolean isLegacyExcelMode() { return legacyExcelMode; }
    public void setLegacyExcelMode(boolean legacyExcelMode) { this.legacyExcelMode = legacyExcelMode; }
    public ProjectStatus getStatus() { return status; }
    public void setStatus(ProjectStatus status) { this.status = status; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant updatedAt) { this.updatedAt = updatedAt; }
}
