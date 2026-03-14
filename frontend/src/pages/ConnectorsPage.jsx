/**
 * pages/ConnectorsPage.jsx
 * Manage data sources (CSV, DB, API, Google Sheets, etc.)
 */

import { ConnectorForm, ConnectorList } from '../components/connectors'

export default function ConnectorsPage() {
  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Data Sources</h1>
      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-1">
          <ConnectorForm />
        </div>
        <div className="col-span-2">
          <ConnectorList />
        </div>
      </div>
    </div>
  )
}
