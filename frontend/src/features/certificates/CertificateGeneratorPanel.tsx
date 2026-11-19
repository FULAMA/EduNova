import { useState } from "react"
import { generateCertificate, listStudentCertificates, type CertificateResponse } from "./certificate.service"
import styles from "./CertificateGeneratorPanel.module.css"

interface Props {
  studentId: string
}

const CERTIFICATE_TYPES = [
  { value: "SCHOOL_ENROLLMENT", label: "Attestation d'inscription" },
  { value: "ATTENDANCE", label: "Attestation de fréquentation" },
  { value: "RESULTS_TRANSCRIPT", label: "Relevé de notes" },
  { value: "GOOD_CONDUCT", label: "Certificat de bonne conduite" },
]

export function CertificateGeneratorPanel({ studentId }: Props) {
  const [certType, setCertType] = useState("SCHOOL_ENROLLMENT")
  const [academicYear, setAcademicYear] = useState("2024-2025")
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<CertificateResponse | null>(null)
  const [certificates, setCertificates] = useState<CertificateResponse[]>([])
  const [error, setError] = useState("")
  const [showHistory, setShowHistory] = useState(false)

  async function handleGenerate() {
    setLoading(true)
    setError("")
    setResult(null)
    try {
      const cert = await generateCertificate(studentId, certType, academicYear)
      setResult(cert)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur inconnue")
    } finally {
      setLoading(false)
    }
  }

  async function handleLoadHistory() {
    try {
      const certs = await listStudentCertificates(studentId)
      setCertificates(certs)
      setShowHistory(true)
    } catch {
      setError("Impossible de charger l'historique")
    }
  }

  return (
    <div className={styles.panel} data-testid="certificate-generator-panel">
      <h3 className={styles.title}>🎓 Génération de certificats IA</h3>

      <div className={styles.form}>
        <label className={styles.label}>
          Type de certificat
          <select
            value={certType}
            onChange={(e) => setCertType(e.target.value)}
            className={styles.select}
          >
            {CERTIFICATE_TYPES.map((t) => (
              <option key={t.value} value={t.value}>{t.label}</option>
            ))}
          </select>
        </label>

        <label className={styles.label}>
          Année académique
          <input
            type="text"
            value={academicYear}
            onChange={(e) => setAcademicYear(e.target.value)}
            className={styles.input}
            placeholder="2024-2025"
          />
        </label>

        <button
          onClick={handleGenerate}
          disabled={loading}
          className={styles.generateBtn}
          data-testid="generate-certificate-btn"
        >
          {loading ? "Génération en cours..." : "Générer le certificat"}
        </button>
      </div>

      {error && <div className={styles.error}>{error}</div>}

      {result && (
        <div className={styles.result} data-testid="certificate-result">
          <p>✅ Certificat généré avec succès</p>
          <p><strong>Type :</strong> {result.certificate_type}</p>
          <p><strong>QR Code :</strong> {result.qr_verification_code}</p>
          <a
            href={`/certificates/${result.id}/pdf`}
            target="_blank"
            rel="noopener noreferrer"
            className={styles.downloadLink}
          >
            📄 Télécharger le PDF
          </a>
        </div>
      )}

      <button onClick={handleLoadHistory} className={styles.historyBtn}>
        {showHistory ? "Masquer" : "Voir"} l'historique
      </button>

      {showHistory && certificates.length > 0 && (
        <ul className={styles.historyList}>
          {certificates.map((c) => (
            <li key={c.id} className={styles.historyItem}>
              <span>{c.certificate_type}</span>
              <span>{c.academic_year}</span>
              <span>{c.generated_at.slice(0, 10)}</span>
              <a href={`/certificates/${c.id}/pdf`} target="_blank" rel="noopener noreferrer">
                PDF
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
