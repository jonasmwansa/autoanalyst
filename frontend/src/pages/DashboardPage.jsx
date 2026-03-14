import { OverviewCard, RunsList } from '../components/dashboard'

export default function DashboardPage() {
  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Dashboard</h1>
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <OverviewCard title="Total Runs" value="0" icon="📊" />
        <OverviewCard title="Data Sources" value="0" icon="📁" />
        <OverviewCard title="Success Rate" value="0%" icon="✓" />
        <OverviewCard title="Last Run" value="Never" icon="⏱" />
      </div>
      <RunsList />
    </div>
  )
}
