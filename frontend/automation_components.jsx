/**
 * Complete React Frontend for AutoAnalyst Automation System
 * Components for datasets, pipelines, analysis, and reporting
 */

// ============= API Service =============
// frontend/src/services/automationApi.js

import axios from 'axios';

const API_BASE = '/api/automation';

export const automationApi = {
  // ---- Datasets ----
  datasets: {
    list: () => axios.get(`${API_BASE}/datasets/`),
    create: (data) => axios.post(`${API_BASE}/datasets/`, data),
    update: (id, data) => axios.patch(`${API_BASE}/datasets/${id}/`, data),
    delete: (id) => axios.delete(`${API_BASE}/datasets/${id}/`),
    sync: (id) => axios.post(`${API_BASE}/datasets/${id}/sync_now/`),
    validate: (id) => axios.post(`${API_BASE}/datasets/${id}/validate/`),
    preview: (id) => axios.get(`${API_BASE}/datasets/${id}/preview/`),
  },

  // ---- Pipelines ----
  pipelines: {
    list: () => axios.get(`${API_BASE}/pipelines/`),
    create: (data) => axios.post(`${API_BASE}/pipelines/`, data),
    update: (id, data) => axios.patch(`${API_BASE}/pipelines/${id}/`, data),
    delete: (id) => axios.delete(`${API_BASE}/pipelines/${id}/`),
    runNow: (id) => axios.post(`${API_BASE}/pipelines/${id}/run_now/`),
    history: (id) => axios.get(`${API_BASE}/pipelines/${id}/runs_history/`),
    statistics: (id) => axios.get(`${API_BASE}/pipelines/${id}/statistics/`),
  },

  // ---- Runs ----
  runs: {
    list: () => axios.get(`${API_BASE}/runs/`),
    detail: (id) => axios.get(`${API_BASE}/runs/${id}/`),
    export: (id) => axios.get(`${API_BASE}/runs/${id}/export/`),
  },

  // ---- Findings ----
  findings: {
    list: () => axios.get(`${API_BASE}/findings/`),
    bySeverity: () => axios.get(`${API_BASE}/findings/by_severity/`),
    byType: () => axios.get(`${API_BASE}/findings/by_type/`),
    markReviewed: (id) => axios.post(`${API_BASE}/findings/${id}/mark_reviewed/`),
  },

  // ---- Reports ----
  reports: {
    list: () => axios.get(`${API_BASE}/reports/`),
    download: (id) => axios.get(`${API_BASE}/reports/${id}/download/`),
    html: (id) => axios.get(`${API_BASE}/reports/${id}/html/`),
  },
};

// ============= Components =============

// frontend/src/components/automation/DatasetUpload.jsx
import React, { useState } from 'react';
import { automationApi } from '../../services/automationApi';
import './DatasetUpload.css';

export const DatasetUpload = ({ onSuccess }) => {
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    source_type: 'csv',
    file: null,
  });
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);

  const handleChange = (e) => {
    const { name, value, files } = e.target;
    if (name === 'file') {
      setFormData({ ...formData, file: files[0] });
    } else {
      setFormData({ ...formData, [name]: value });
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setUploading(true);
    setError(null);

    try {
      const data = new FormData();
      data.append('name', formData.name);
      data.append('description', formData.description);
      data.append('source_type', formData.source_type);
      
      if (formData.source_type === 'csv' || formData.source_type === 'excel') {
        data.append('config', JSON.stringify({
          file_path: formData.file.name,
        }));
      }

      const response = await automationApi.datasets.create(data);
      
      // Upload file
      if (formData.file) {
        const fileFormData = new FormData();
        fileFormData.append('file', formData.file);
        // File upload endpoint would go here
      }

      onSuccess(response.data);
      setFormData({ name: '', description: '', source_type: 'csv', file: null });
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="dataset-upload">
      <h2>📥 Upload Dataset</h2>
      
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label>Dataset Name *</label>
          <input
            type="text"
            name="name"
            value={formData.name}
            onChange={handleChange}
            placeholder="Enter dataset name"
            required
          />
        </div>

        <div className="form-group">
          <label>Description</label>
          <textarea
            name="description"
            value={formData.description}
            onChange={handleChange}
            placeholder="What does this dataset contain?"
            rows={3}
          />
        </div>

        <div className="form-group">
          <label>Source Type *</label>
          <select
            name="source_type"
            value={formData.source_type}
            onChange={handleChange}
          >
            <option value="csv">CSV File</option>
            <option value="excel">Excel File</option>
            <option value="sheets">Google Sheets</option>
            <option value="database">Database Connection</option>
          </select>
        </div>

        {(formData.source_type === 'csv' || formData.source_type === 'excel') && (
          <div className="form-group">
            <label>File Upload *</label>
            <input
              type="file"
              name="file"
              onChange={handleChange}
              accept=".csv,.xlsx,.xls"
              required
            />
          </div>
        )}

        {error && <div className="error-message">{error}</div>}

        <button type="submit" disabled={uploading} className="btn-primary">
          {uploading ? '⏳ Uploading...' : '📤 Upload Dataset'}
        </button>
      </form>
    </div>
  );
};

// frontend/src/components/automation/PipelineBuilder.jsx
import React, { useState, useEffect } from 'react';
import { automationApi } from '../../services/automationApi';
import './PipelineBuilder.css';

export const PipelineBuilder = ({ datasetId, onSuccess }) => {
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    dataset: datasetId,
    analysis_types: [],
    ai_enabled: true,
    schedule_enabled: false,
    schedule_frequency: 'daily',
    delivery_methods: [],
    delivery_recipients: {},
  });

  const[submitting, setSubmitting] = useState(false);

  const analysisTypes = [
    { id: 'quality', label: '📊 Data Quality', description: 'Detect missing values, duplicates, inconsistencies' },
    { id: 'statistical', label: '📈 Statistical', description: 'Descriptive stats, distributions, correlations' },
    { id: 'behavioral', label: '👥 Behavioral', description: 'RFM analysis, segmentation, clustering' },
    { id: 'patterns', label: '🔍 Patterns', description: 'Trends, seasonality, anomalies' },
  ];

  const deliveryMethods = [
    { id: 'email', label: '📧 Email' },
    { id: 'slack', label: '💬 Slack' },
    { id: 'teams', label: '👔 Microsoft Teams' },
    { id: 's3', label: '☁️ AWS S3' },
  ];

  const handleToggleAnalysis = (analysisId) => {
    setFormData({
      ...formData,
      analysis_types: formData.analysis_types.includes(analysisId)
        ? formData.analysis_types.filter(a => a !== analysisId)
        : [...formData.analysis_types, analysisId],
    });
  };

  const handleToggleDelivery = (method) => {
    setFormData({
      ...formData,
      delivery_methods: formData.delivery_methods.includes(method)
        ? formData.delivery_methods.filter(m => m !== method)
        : [...formData.delivery_methods, method],
    });
  };

  const handleAddRecipient = (method) => {
    const email = prompt(`Enter email for ${method}:`);
    if (email) {
      setFormData({
        ...formData,
        delivery_recipients: {
          ...formData.delivery_recipients,
          [method]: [
            ...(formData.delivery_recipients[method] || []),
            email,
          ],
        },
      });
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);

    try {
      const response = await automationApi.pipelines.create(formData);
      onSuccess(response.data);
    } catch (error) {
      alert(`Error: ${error.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="pipeline-builder">
      <h2>🔧 Create Analysis Pipeline</h2>

      <form onSubmit={handleSubmit}>
        {/* Basic Info */}
        <div className="section">
          <h3>📋 Basic Information</h3>

          <div className="form-group">
            <label>Pipeline Name *</label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              placeholder="e.g., Daily Sales Analysis"
              required
            />
          </div>

          <div className="form-group">
            <label>Description</label>
            <textarea
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              placeholder="What will this pipeline analyze?"
              rows={3}
            />
          </div>
        </div>

        {/* Analysis Types */}
        <div className="section">
          <h3>📊 Analysis Types</h3>
          <p>Select which analyses to run automatically</p>

          <div className="checkbox-grid">
            {analysisTypes.map(type => (
              <label key={type.id} className="checkbox-card">
                <input
                  type="checkbox"
                  checked={formData.analysis_types.includes(type.id)}
                  onChange={() => handleToggleAnalysis(type.id)}
                />
                <div>
                  <strong>{type.label}</strong>
                  <p>{type.description}</p>
                </div>
              </label>
            ))}
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={formData.ai_enabled}
              onChange={(e) => setFormData({ ...formData, ai_enabled: e.target.checked })}
            />
            <span>🤖 Enable AI Insights (GPT-4o)</span>
          </label>
        </div>

        {/* Scheduling */}
        <div className="section">
          <h3>⏱️ Scheduling</h3>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={formData.schedule_enabled}
              onChange={(e) => setFormData({ ...formData, schedule_enabled: e.target.checked })}
            />
            <span>Enable Automatic Scheduling</span>
          </label>

          {formData.schedule_enabled && (
            <div className="form-group">
              <label>Frequency</label>
              <select
                value={formData.schedule_frequency}
                onChange={(e) => setFormData({ ...formData, schedule_frequency: e.target.value })}
              >
                <option value="hourly">Every Hour</option>
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
              </select>
            </div>
          )}
        </div>

        {/* Delivery */}
        <div className="section">
          <h3>📤 Result Delivery</h3>

          <div className="checkbox-grid">
            {deliveryMethods.map(method => (
              <label key={method.id} className="checkbox-card">
                <input
                  type="checkbox"
                  checked={formData.delivery_methods.includes(method.id)}
                  onChange={() => handleToggleDelivery(method.id)}
                />
                <span>{method.label}</span>
              </label>
            ))}
          </div>

          {formData.delivery_methods.length > 0 && (
            <div className="recipients-section">
              {formData.delivery_methods.map(method => (
                <div key={method} className="recipient-group">
                  <label>{method.toUpperCase()} Recipients</label>
                  <div className="recipient-list">
                    {(formData.delivery_recipients[method] || []).map((recipient, idx) => (
                      <span key={idx} className="badge">
                        {recipient}
                        <button
                          type="button"
                          onClick={() => {
                            setFormData({
                              ...formData,
                              delivery_recipients: {
                                ...formData.delivery_recipients,
                                [method]: formData.delivery_recipients[method].filter((_, i) => i !== idx),
                              },
                            });
                          }}
                        >
                          ✕
                        </button>
                      </span>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => handleAddRecipient(method)}
                  >
                    + Add {method}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="button-group">
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? '⏳ Creating...' : '✓ Create Pipeline'}
          </button>
        </div>
      </form>
    </div>
  );
};

// frontend/src/components/automation/PipelineRunResults.jsx
import React, { useState, useEffect } from 'react';
import { automationApi } from '../../services/automationApi';
import './PipelineRunResults.css';

export const PipelineRunResults = ({ runId }) => {
  const [run, setRun] = useState(null);
  const [findings, setFindings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadRunResults();
  }, [runId]);

  const loadRunResults = async () => {
    try {
      const response = await automationApi.runs.detail(runId);
      setRun(response.data);
      setFindings(response.data.findings || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <div className="loading">Loading results...</div>;
  if (error) return <div className="error">Error: {error}</div>;
  if (!run) return <div>No results found</div>;

  const severityColor = {
    critical: '#e74c3c',
    high: '#e67e22',
    medium: '#f39c12',
    low: '#27ae60',
  };

  const findingsBySeverity = {
    critical: findings.filter(f => f.severity === 'critical').length,
    high: findings.filter(f => f.severity === 'high').length,
    medium: findings.filter(f => f.severity === 'medium').length,
    low: findings.filter(f => f.severity === 'low').length,
  };

  return (
    <div className="pipeline-results">
      <div className="header">
        <h1>📊 Analysis Results</h1>
        <div className="meta">
          <span>Rows Analyzed: {run.rows_processed.toLocaleString()}</span>
          <span>Duration: {run.duration_formatted}</span>
          <span>Cost: ${run.estimated_cost.toFixed(4)}</span>
        </div>
      </div>

      {/* Findings Summary */}
      <div className="summary-grid">
        <div className="card">
          <h3>Total Findings</h3>
          <p className="number">{run.total_findings}</p>
        </div>
        <div className="card Critical">
          <h3>🔴 Critical</h3>
          <p className="number">{findingsBySeverity.critical}</p>
        </div>
        <div className="card high">
          <h3>🟠 High</h3>
          <p className="number">{findingsBySeverity.high}</p>
        </div>
        <div className="card medium">
          <h3>🟡 Medium</h3>
          <p className="number">{findingsBySeverity.medium}</p>
        </div>
        <div className="card low">
          <h3>🟢 Low</h3>
          <p className="number">{findingsBySeverity.low}</p>
        </div>
      </div>

      {/* Findings List */}
      <div className="findings-section">
        <h2>🔍 Detailed Findings</h2>
        <div className="findings-list">
          {findings.map(finding => (
            <div key={finding.id} className="finding-card" style={{
              borderLeftColor: severityColor[finding.severity]
            }}>
              <h3>{finding.title}</h3>
              <p className="severity" style={{ color: severityColor[finding.severity] }}>
                {finding.severity_display} • Confidence: {(finding.confidence * 100).toFixed(0)}%
              </p>
              <p className="description">{finding.description}</p>

              {finding.recommendations && finding.recommendations.length > 0 && (
                <div className="recommendations">
                  <strong>Recommendations:</strong>
                  <ul>
                    {finding.recommendations.map((rec, idx) => (
                      <li key={idx}>{rec}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="actions">
                <button className="btn-secondary">✓ Mark Reviewed</button>
                <button className="btn-secondary">📝 Add Note</button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Download Report */}
      <div className="report-section">
        <h2>📄 Reports</h2>
        {run.reports && run.reports.length > 0 ? (
          <div className="reports-list">
            {run.reports.map(report => (
              <div key={report.id} className="report-item">
                <span>{report.title}</span>
                <button className="btn-primary">⬇️ Download</button>
              </div>
            ))}
          </div>
        ) : (
          <p>No reports generated yet</p>
        )}
      </div>
    </div>
  );
};

export default {
  DatasetUpload,
  PipelineBuilder,
  PipelineRunResults,
};
