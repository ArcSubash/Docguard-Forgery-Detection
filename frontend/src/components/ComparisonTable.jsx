import { CheckCircle2, XCircle, Minus } from 'lucide-react'

export default function ComparisonTable({ comparison = {} }) {
  const rows = [
    { field: 'Name', key: 'name' },
    { field: 'Certificate ID', key: 'certificateId' },
    { field: 'Course / Program', key: 'course' },
    { field: 'Issue Date', key: 'issueDate' },
  ]

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-gray-100">
            <th className="text-left py-2.5 px-3 text-xs font-semibold text-gray-500 uppercase tracking-wider w-32">Field</th>
            <th className="text-left py-2.5 px-3 text-xs font-semibold text-gray-500 uppercase tracking-wider">Uploaded Document</th>
            <th className="text-left py-2.5 px-3 text-xs font-semibold text-gray-500 uppercase tracking-wider">Official Record</th>
            <th className="text-center py-2.5 px-3 text-xs font-semibold text-gray-500 uppercase tracking-wider w-24">Result</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-50">
          {rows.map(({ field, key }) => {
            const data = comparison[key] || {}
            const { match, uploaded, official } = data
            const hasData = uploaded || official
            const hasBothSides = uploaded && official
            const isMatch = match === true
            const isMismatch = match === false && hasBothSides

            return (
              <tr key={key} className={isMismatch ? 'bg-forgery-50' : ''}>
                <td className="py-3 px-3 font-medium text-gray-700">{field}</td>
                <td className={`py-3 px-3 font-mono text-xs ${isMismatch ? 'text-forgery-700 font-semibold' : 'text-gray-700'}`}>
                  {uploaded || <span className="text-gray-300">Not extracted</span>}
                </td>
                <td className={`py-3 px-3 font-mono text-xs ${isMismatch ? 'text-forgery-700 font-semibold' : 'text-gray-700'}`}>
                  {official || <span className="text-gray-300">Not available</span>}
                </td>
                <td className="py-3 px-3 text-center">
                  {!hasData || !hasBothSides ? (
                    <Minus size={16} className="mx-auto text-gray-300" title={!hasData ? 'No data' : 'Official record unavailable'} />
                  ) : isMatch ? (
                    <div className="flex items-center justify-center gap-1 text-verified-600">
                      <CheckCircle2 size={16} />
                      <span className="text-xs font-semibold">Match</span>
                    </div>
                  ) : (
                    <div className="flex items-center justify-center gap-1 text-forgery-600">
                      <XCircle size={16} />
                      <span className="text-xs font-semibold">Mismatch</span>
                    </div>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
