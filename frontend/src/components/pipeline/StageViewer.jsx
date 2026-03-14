export default function StageViewer() {
  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
      <h3 className="font-semibold mb-4">Pipeline Stages</h3>
      <div className="space-y-4">
        {['Data Loading', 'Cleaning', 'Analysis', 'Findings', 'Summary'].map((stage) => (
          <div key={stage} className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-blue-100 rounded-full flex items-center justify-center text-sm font-semibold text-blue-600">
              ✓
            </div>
            <span>{stage}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
