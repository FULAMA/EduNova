import { Link } from 'react-router-dom'
import { studentStatusLabel } from '../../student-presentation'
import type { Student } from '../../types/student.types'
import './StudentTable.css'

type StudentTableProps = {
  students: Student[]
}

export function StudentTable({ students }: StudentTableProps) {
  return (
    <div className="student-table">
      <div className="student-table__scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Élève</th>
              <th scope="col">Matricule</th>
              <th scope="col">E-mail</th>
              <th scope="col">Statut</th>
              <th scope="col">Identifiant du dossier</th>
            </tr>
          </thead>
          <tbody>
            {students.map((student) => {
              const initials = [student.firstName, student.lastName]
                .map((part) => Array.from(part.trim())[0] ?? '').join('').toLocaleUpperCase('fr')
              return (
                <tr key={student.id}>
                  <td data-label="Élève">
                    <Link to={`/app/students/${encodeURIComponent(student.id)}`} className="student-table__student-link">
                      <span className="student-table__avatar" aria-hidden="true">{initials}</span>
                      <span>
                        <strong>{student.firstName} {student.lastName}</strong>
                        {student.personalDetails?.post_name && <small>Postnom · {student.personalDetails.post_name}</small>}
                      </span>
                    </Link>
                  </td>
                  <td data-label="Matricule">{student.studentNumber || <span className="student-table__muted">Non renseigné</span>}</td>
                  <td data-label="E-mail">{student.email || <span className="student-table__muted">Non renseigné</span>}</td>
                  <td data-label="Statut">
                    <span className={`student-table__status student-table__status--${student.status}`}>
                      {studentStatusLabel(student.status)}
                    </span>
                  </td>
                  <td data-label="Identifiant du dossier"><code>{student.id}</code></td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
