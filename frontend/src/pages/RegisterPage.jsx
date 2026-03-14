/**
 * pages/RegisterPage.jsx
 * Org + user signup
 */

import { RegisterForm } from '../components/auth'

export default function RegisterPage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
      <div className="bg-white rounded-lg shadow-xl p-8 w-full max-w-md">
        <h1 className="text-3xl font-bold text-center mb-2">AutoAnalyst</h1>
        <p className="text-center text-gray-600 mb-8">Data Pipeline Intelligence</p>
        <RegisterForm />
        <p className="text-center text-sm text-gray-600 mt-6">
          Already have an account? <a href="/login" className="text-blue-600 hover:underline">Sign in</a>
        </p>
      </div>
    </div>
  )
}
