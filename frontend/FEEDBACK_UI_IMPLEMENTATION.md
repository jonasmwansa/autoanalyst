# AutoAnalyst: Feedback UI Implementation Guide

## Overview

This guide provides complete React components for collecting user feedback and displaying performance metrics.

---

## PART 1: Feedback Collection Components (5 hours)

### 1.1 FeedbackPanel Component

**File**: `frontend/src/components/feedback/FeedbackPanel.jsx`

```jsx
import React, { useState } from 'react';
import './FeedbackPanel.css';

/**
 * FeedbackPanel: Collects user feedback on findings
 * - Accuracy rating (accurate/partial/inaccurate/unclear)
 * - Usefulness rating (very useful/somewhat useful/not useful)
 * - Quality rating (1-5 stars)
 * - Text feedback
 * - Issue reporting
 */
export const FeedbackPanel = ({ finding, onSubmit, onCancel }) => {
  const [accuracy, setAccuracy] = useState('');
  const [usefulness, setUsefulness] = useState('');
  const [rating, setRating] = useState(0);
  const [notes, setNotes] = useState('');
  const [isApproved, setIsApproved] = useState(false);
  const [actionTaken, setActionTaken] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    try {
      const feedbackData = {
        finding_id: finding.id,
        accuracy,
        usefulness,
        rating: rating || null,
        notes,
        is_approved: isApproved,
        action_taken: actionTaken,
      };

      const response = await fetch('/api/feedback/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('token')}`,
        },
        body: JSON.stringify(feedbackData),
      });

      if (!response.ok) {
        throw new Error('Failed to submit feedback');
      }

      const result = await response.json();
      onSubmit(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="feedback-panel">
      <h3>Review Finding</h3>
      
      <div className="finding-preview">
        <h4>{finding.title}</h4>
        <p>{finding.description}</p>
      </div>

      <form onSubmit={handleSubmit}>
        {/* Accuracy */}
        <fieldset>
          <legend>How accurate is this finding?</legend>
          <div className="radio-group">
            {[
              { value: 'accurate', label: '✓ Accurate' },
              { value: 'partial', label: '◐ Partially Accurate' },
              { value: 'inaccurate', label: '✗ Inaccurate' },
              { value: 'unclear', label: '? Unclear' },
            ].map(option => (
              <label key={option.value}>
                <input
                  type="radio"
                  name="accuracy"
                  value={option.value}
                  checked={accuracy === option.value}
                  onChange={(e) => setAccuracy(e.target.value)}
                  required
                />
                {option.label}
              </label>
            ))}
          </div>
        </fieldset>

        {/* Usefulness */}
        <fieldset>
          <legend>How useful is this finding?</legend>
          <div className="radio-group">
            {[
              { value: 'very_useful', label: '⭐⭐⭐ Very Useful' },
              { value: 'somewhat_useful', label: '⭐⭐ Somewhat Useful' },
              { value: 'not_useful', label: '⭐ Not Useful' },
            ].map(option => (
              <label key={option.value}>
                <input
                  type="radio"
                  name="usefulness"
                  value={option.value}
                  checked={usefulness === option.value}
                  onChange={(e) => setUsefulness(e.target.value)}
                  required
                />
                {option.label}
              </label>
            ))}
          </div>
        </fieldset>

        {/* Rating */}
        <fieldset>
          <legend>Quality Rating</legend>
          <div className="star-rating">
            {[1, 2, 3, 4, 5].map(star => (
              <button
                key={star}
                type="button"
                className={`star ${star <= rating ? 'active' : ''}`}
                onClick={() => setRating(star)}
                title={`${star} stars`}
              >
                ★
              </button>
            ))}
          </div>
          {rating > 0 && <span className="rating-text">{rating}/5</span>}
        </fieldset>

        {/* Notes */}
        <fieldset>
          <legend>Additional Feedback (Optional)</legend>
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Share specific feedback, corrections, or context..."
            rows={4}
          />
        </fieldset>

        {/* Approved */}
        <fieldset>
          <legend>Did this finding help?</legend>
          <label>
            <input
              type="checkbox"
              checked={isApproved}
              onChange={(e) => setIsApproved(e.target.checked)}
            />
            Yes, this finding was helpful and actionable
          </label>
          {isApproved && (
            <textarea
              value={actionTaken}
              onChange={(e) => setActionTaken(e.target.value)}
              placeholder="What action did you take based on this finding?"
              rows={3}
            />
          )}
        </fieldset>

        {error && <div className="error-message">{error}</div>}

        <div className="button-group">
          <button type="submit" disabled={submitting} className="primary">
            {submitting ? '⏳ Submitting...' : '✓ Submit Feedback'}
          </button>
          <button type="button" onClick={onCancel} className="secondary">
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
};
```

### 1.2 Styles

**File**: `frontend/src/components/feedback/FeedbackPanel.css`

```css
.feedback-panel {
  background: white;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 20px;
  max-width: 600px;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

.feedback-panel h3 {
  margin-top: 0;
  color: #333;
  font-size: 18px;
  margin-bottom: 20px;
}

.feedback-panel .finding-preview {
  background: #f5f5f5;
  padding: 12px;
  border-radius: 4px;
  margin-bottom: 20px;
  border-left: 3px solid #2196F3;
}

.feedback-panel .finding-preview h4 {
  margin: 0 0 8px 0;
  color: #1976D2;
}

.feedback-panel .finding-preview p {
  margin: 0;
  color: #666;
  font-size: 14px;
}

.feedback-panel form {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.feedback-panel fieldset {
  border: none;
  padding: 0;
  margin: 0;
}

.feedback-panel legend {
  font-weight: 600;
  color: #333;
  margin-bottom: 12px;
  display: block;
}

.radio-group {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.radio-group label {
  display: flex;
  align-items: center;
  cursor: pointer;
  padding: 8px;
  border-radius: 4px;
  transition: background 0.2s;
}

.radio-group label:hover {
  background: #f5f5f5;
}

.radio-group input[type="radio"] {
  margin-right: 10px;
  cursor: pointer;
  width: 18px;
  height: 18px;
}

.star-rating {
  display: flex;
  gap: 8px;
  margin-bottom: 10px;
}

.star-rating .star {
  background: none;
  border: none;
  font-size: 28px;
  cursor: pointer;
  color: #ddd;
  transition: color 0.2s;
  padding: 0;
}

.star-rating .star:hover,
.star-rating .star.active {
  color: #ffc107;
}

.rating-text {
  margin-left: 10px;
  color: #666;
  font-size: 14px;
}

.feedback-panel textarea {
  width: 100%;
  padding: 10px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-family: inherit;
  font-size: 14px;
  resize: vertical;
}

.feedback-panel textarea:focus {
  outline: none;
  border-color: #2196F3;
  box-shadow: 0 0 0 3px rgba(33, 150, 243, 0.1);
}

.button-group {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
}

.button-group button {
  padding: 10px 16px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
  font-weight: 600;
  transition: all 0.2s;
}

.button-group .primary {
  background: #2196F3;
  color: white;
}

.button-group .primary:hover {
  background: #1976D2;
}

.button-group .primary:disabled {
  background: #ccc;
  cursor: not-allowed;
}

.button-group .secondary {
  background: #f5f5f5;
  color: #333;
  border: 1px solid #ddd;
}

.button-group .secondary:hover {
  background: #e0e0e0;
}

.error-message {
  padding: 10px;
  background: #ffebee;
  color: #c62828;
  border-radius: 4px;
  font-size: 14px;
}
```

### 1.3 Issue Report Component

**File**: `frontend/src/components/feedback/IssueReportForm.jsx`

```jsx
import React, { useState } from 'react';

/**
 * IssueReportForm: Report issues with findings
 * Helps identify systematic AI weaknesses
 */
export const IssueReportForm = ({ finding, onSubmit, onCancel }) => {
  const [category, setCategory] = useState('');
  const [description, setDescription] = useState('');
  const [correction, setCorrection] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const issues = [
    { value: 'hallucination', label: '🚨 Hallucination - Finding details not in data' },
    { value: 'incomplete', label: '⚠️ Incomplete - Missing important details' },
    { value: 'conflicting', label: '🔄 Conflicting - Contradicts another finding' },
    { value: 'interpretation', label: '❌ Misinterpretation - Wrong data reading' },
    { value: 'severity', label: '📊 Wrong Severity - Severity level incorrect' },
    { value: 'confidence', label: '📈 Wrong Confidence - Confidence score off' },
    { value: 'other', label: '❓ Other' },
  ];

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);

    try {
      const response = await fetch('/api/issue-reports/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('token')}`,
        },
        body: JSON.stringify({
          finding: finding.id,
          issue_category: category,
          description,
          suggested_correction: correction,
        }),
      });

      if (!response.ok) throw new Error('Failed to submit report');
      onSubmit();
    } catch (err) {
      alert(`Error: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="issue-report-form">
      <h3>Report Issue</h3>
      <form onSubmit={handleSubmit}>
        <fieldset>
          <legend>What's the issue?</legend>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            required
          >
            <option value="">-- Select Issue Type --</option>
            {issues.map(issue => (
              <option key={issue.value} value={issue.value}>
                {issue.label}
              </option>
            ))}
          </select>
        </fieldset>

        <fieldset>
          <legend>Describe the issue</legend>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Explain what's wrong with this finding..."
            rows={4}
            required
          />
        </fieldset>

        <fieldset>
          <legend>Suggested Correction (Optional)</legend>
          <textarea
            value={correction}
            onChange={(e) => setCorrection(e.target.value)}
            placeholder="How should this finding be corrected?"
            rows={3}
          />
        </fieldset>

        <div className="button-group">
          <button type="submit" disabled={submitting}>
            {submitting ? '⏳ Reporting...' : '📝 Submit Report'}
          </button>
          <button type="button" onClick={onCancel}>Cancel</button>
        </div>
      </form>
    </div>
  );
};
```

---

## PART 2: Performance Metrics Dashboard (4 hours)

### 2.1 Metrics Dashboard

**File**: `frontend/src/components/dashboard/MetricsDashboard.jsx`

```jsx
import React, { useState, useEffect } from 'react';
import './MetricsDashboard.css';

/**
 * MetricsDashboard: Display AI performance metrics
 * - Accuracy rates by finding type
 * - Success rates by stage
 * - Model performance comparison
 * - Trend analysis
 */
export const MetricsDashboard = () => {
  const [metrics, setMetrics] = useState(null);
  const [typeMetrics, setTypeMetrics] = useState([]);
  const [stageMetrics, setStageMetrics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchMetrics();
    const interval = setInterval(fetchMetrics, 60000); // Refresh every minute
    return () => clearInterval(interval);
  }, []);

  const fetchMetrics = async () => {
    try {
      const [metricsRes, typeRes, stageRes] = await Promise.all([
        fetch('/api/feedback/stats/', {
          headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` }
        }),
        fetch('/admin/core/findingtype-metrics/', {
          headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` }
        }),
        fetch('/admin/core/stagemetrics/', {
          headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` }
        }),
      ]);

      if (metricsRes.ok) {
        const data = await metricsRes.json();
        setMetrics(data);
      }

      if (typeRes.ok) {
        const data = await typeRes.json();
        setTypeMetrics(data.results || []);
      }

      if (stageRes.ok) {
        const data = await stageRes.json();
        setStageMetrics(data.results || []);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <div className="loading">Loading metrics...</div>;
  if (error) return <div className="error">Error: {error}</div>;

  return (
    <div className="metrics-dashboard">
      <h2>AI Performance Metrics</h2>

      {/* Summary Stats */}
      <div className="summary-cards">
        <MetricCard
          title="Overall Accuracy"
          value={metrics?.accuracy_rate?.toFixed(1)}
          unit="%"
          icon="📊"
        />
        <MetricCard
          title="Usefulness Rate"
          value={metrics?.usefulness_rate?.toFixed(1)}
          unit="%"
          icon="✨"
        />
        <MetricCard
          title="Total Feedback"
          value={metrics?.total_feedback}
          icon="💬"
        />
        <MetricCard
          title="Avg Rating"
          value={metrics?.avg_rating?.toFixed(1)}
          unit="/5"
          icon="⭐"
        />
      </div>

      {/* By Finding Type */}
      <section className="section">
        <h3>Performance by Finding Type</h3>
        <table className="metrics-table">
          <thead>
            <tr>
              <th>Finding Type</th>
              <th>Generated</th>
              <th>Validated</th>
              <th>Accuracy</th>
              <th>Usefulness</th>
              <th>Avg Rating</th>
            </tr>
          </thead>
          <tbody>
            {typeMetrics.map(metric => (
              <tr key={metric.id}>
                <td><strong>{metric.finding_type}</strong></td>
                <td>{metric.total_generated}</td>
                <td>{metric.total_validated}</td>
                <td>
                  <ProgressBar
                    value={metric.accuracy_rate}
                    label={`${metric.accuracy_rate.toFixed(1)}%`}
                  />
                </td>
                <td>
                  <ProgressBar
                    value={metric.usefulness_rate}
                    label={`${metric.usefulness_rate.toFixed(1)}%`}
                  />
                </td>
                <td>{metric.avg_rating.toFixed(1)} ⭐</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {/* By Stage */}
      <section className="section">
        <h3>Performance by Pipeline Stage</h3>
        <table className="metrics-table">
          <thead>
            <tr>
              <th>Stage</th>
              <th>Total Runs</th>
              <th>Success Rate</th>
              <th>Avg Duration</th>
              <th>Tokens Used</th>
            </tr>
          </thead>
          <tbody>
            {stageMetrics.map(metric => (
              <tr key={metric.id}>
                <td><strong>{metric.stage}</strong></td>
                <td>{metric.total_runs}</td>
                <td>
                  <ProgressBar
                    value={metric.success_rate}
                    label={`${metric.success_rate.toFixed(1)}%`}
                    color="success"
                  />
                </td>
                <td>{(metric.avg_duration_seconds / 60).toFixed(1)}m</td>
                <td>{metric.avg_tokens_used.toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
};

const MetricCard = ({ title, value, unit = '', icon = '' }) => (
  <div className="metric-card">
    <div className="icon">{icon}</div>
    <div className="content">
      <h4>{title}</h4>
      <p className="value">
        {value ?? 'N/A'}
        <span className="unit">{unit}</span>
      </p>
    </div>
  </div>
);

const ProgressBar = ({ value, label, color = 'default' }) => (
  <div className="progress-container">
    <div className={`progress ${color}`} style={{ width: `${Math.min(value, 100)}%` }} />
    <span className="progress-label">{label}</span>
  </div>
);
```

### 2.2 Dashboard Styles

**File**: `frontend/src/components/dashboard/MetricsDashboard.css`

```css
.metrics-dashboard {
  padding: 20px;
  background: #f9f9f9;
  border-radius: 8px;
}

.metrics-dashboard h2 {
  margin-top: 0;
  color: #333;
  margin-bottom: 30px;
}

.summary-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
  margin-bottom: 40px;
}

.metric-card {
  background: white;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 16px;
  display: flex;
  align-items: center;
  gap: 16px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
  transition: transform 0.2s, box-shadow 0.2s;
}

.metric-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
}

.metric-card .icon {
  font-size: 32px;
}

.metric-card .content {
  flex: 1;
}

.metric-card h4 {
  margin: 0;
  color: #666;
  font-size: 12px;
  text-transform: uppercase;
  font-weight: 600;
}

.metric-card .value {
  margin: 8px 0 0 0;
  font-size: 28px;
  font-weight: bold;
  color: #333;
}

.metric-card .unit {
  font-size: 16px;
  color: #999;
  margin-left: 4px;
}

.section {
  background: white;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 20px;
}

.section h3 {
  margin-top: 0;
  color: #333;
  margin-bottom: 16px;
}

.metrics-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}

.metrics-table th {
  background: #f5f5f5;
  padding: 12px;
  text-align: left;
  color: #666;
  font-weight: 600;
  border-bottom: 2px solid #e0e0e0;
}

.metrics-table td {
  padding: 12px;
  border-bottom: 1px solid #e0e0e0;
}

.metrics-table tr:hover {
  background: #f9f9f9;
}

.progress-container {
  display: flex;
  align-items: center;
  gap: 8px;
  position: relative;
  height: 24px;
}

.progress {
  background: #2196F3;
  height: 6px;
  border-radius: 3px;
  min-width: 50px;
  transition: width 0.3s;
}

.progress.success {
  background: #4CAF50;
}

.progress.warning {
  background: #FFC107;
}

.progress.error {
  background: #F44336;
}

.progress-label {
  font-size: 12px;
  color: #666;
  min-width: 45px;
}

.loading {
  text-align: center;
  padding: 40px;
  color: #666;
}

.error {
  background: #ffebee;
  color: #c62828;
  padding: 16px;
  border-radius: 4px;
  margin-bottom: 20px;
}
```

---

## PART 3: Integrate into Finding View (2 hours)

### 3.1 Update Finding View

**File**: `frontend/src/pages/FindingDetailsPage.jsx`

```jsx
import React, { useState } from 'react';
import { FeedbackPanel } from '../components/feedback/FeedbackPanel';
import { IssueReportForm } from '../components/feedback/IssueReportForm';
import './FindingDetailsPage.css';

export const FindingDetailsPage = ({ findingId }) => {
  const [finding, setFinding] = useState(null);
  const [showFeedback, setShowFeedback] = useState(false);
  const [showIssueReport, setShowIssueReport] = useState(false);
  const [feedback, setFeedback] = useState(null);

  // ... existing finding fetch logic ...

  const handleFeedbackSubmit = (feedbackData) => {
    setFeedback(feedbackData);
    setShowFeedback(false);
    alert('✓ Thank you for your feedback!');
  };

  const handleIssueSubmit = () => {
    setShowIssueReport(false);
    alert('✓ Issue reported successfully');
  };

  if (!finding) return <div>Loading...</div>;

  return (
    <div className="finding-details">
      {/* Existing finding content */}
      <div className="finding-content">
        <h1>{finding.title}</h1>
        <p>{finding.description}</p>
        {/* ... more details ... */}
      </div>

      {/* Feedback Section */}
      <div className="feedback-section">
        <h3>Help us improve</h3>
        {feedback ? (
          <div className="feedback-submitted">
            <p>✓ You've reviewed this finding</p>
            <p>Accuracy: {feedback.accuracy_display}</p>
            <p>Usefulness: {feedback.usefulness_display}</p>
            <button onClick={() => setFeedback(null)}>Change feedback</button>
          </div>
        ) : (
          <>
            <p>Your feedback helps our AI improve</p>
            {!showFeedback && !showIssueReport && (
              <div className="feedback-actions">
                <button 
                  className="primary"
                  onClick={() => setShowFeedback(true)}
                >
                  ✓ Review Finding
                </button>
                <button 
                  className="secondary"
                  onClick={() => setShowIssueReport(true)}
                >
                  🐛 Report Issue
                </button>
              </div>
            )}
          </>
        )}

        {showFeedback && (
          <FeedbackPanel
            finding={finding}
            onSubmit={handleFeedbackSubmit}
            onCancel={() => setShowFeedback(false)}
          />
        )}

        {showIssueReport && (
          <IssueReportForm
            finding={finding}
            onSubmit={handleIssueSubmit}
            onCancel={() => setShowIssueReport(false)}
          />
        )}
      </div>
    </div>
  );
};
```

### 3.2 Add to Navigation

**File**: `frontend/src/components/shared/Navigation.jsx`

Add to navigation:
```jsx
import { MetricsDashboard } from './MetricsDashboard';

<NavLink to="/metrics">
  📊 AI Metrics
</NavLink>
```

---

## SETUP CHECKLIST

Frontend:
- [ ] Create `components/feedback/FeedbackPanel.jsx` & CSS
- [ ] Create `components/feedback/IssueReportForm.jsx`
- [ ] Create `components/dashboard/MetricsDashboard.jsx` & CSS
- [ ] Update `pages/FindingDetailsPage.jsx`
- [ ] Add routes to React Router
- [ ] Update navigation
- [ ] Test feedback submission
- [ ] Test metrics display

---

**Total Implementation Time**: ~11 hours  
**Complete learning system with UI**
