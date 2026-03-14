"""
Core services for data analysis automation.
Handles data validation, analysis, AI insights, and reporting.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Tuple
from datetime import datetime, timedelta
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
import json
import logging
from decimal import Decimal

logger = logging.getLogger(__name__)


class DataValidationService:
    """Service for data validation and quality checks."""
    
    @staticmethod
    def validate_dataset(df: pd.DataFrame) -> Dict[str, Any]:
        """
        Comprehensive data quality validation.
        Returns quality score (0-100) and issues found.
        """
        issues = []
        scores = {}
        
        # Completeness
        missing_pct = (df.isnull().sum() / len(df)) * 100
        completeness_score = 100 - missing_pct.mean()
        scores['completeness'] = completeness_score
        
        for col in df.columns:
            if missing_pct[col] > 50:
                issues.append({
                    'column': col,
                    'type': 'HIGH_NULL_RATIO',
                    'severity': 'HIGH',
                    'message': f'{col} has {missing_pct[col]:.1f}% missing values',
                    'value': missing_pct[col]
                })
        
        # Uniqueness
        uniqueness_score = 100
        for col in df.select_dtypes(include=['object']).columns:
            dup_pct = (df[col].duplicated().sum() / len(df)) * 100
            if dup_pct > 50:
                uniqueness_score -= 20
                issues.append({
                    'column': col,
                    'type': 'HIGH_DUPLICATES',
                    'severity': 'MEDIUM',
                    'message': f'{col} has {dup_pct:.1f}% duplicates',
                    'value': dup_pct
                })
        
        scores['uniqueness'] = max(uniqueness_score, 0)
        
        # Consistency
        consistency_score = 100
        for col in df.columns:
            if df[col].dtype in ['object']:
                try:
                    variance = df[col].value_counts().std()
                    if variance > df[col].value_counts().mean() * 5:
                        consistency_score -= 10
                except:
                    pass
        
        scores['consistency'] = max(consistency_score, 0)
        
        # Overall quality score
        overall_score = (scores['completeness'] * 0.4 + 
                        scores['uniqueness'] * 0.3 + 
                        scores['consistency'] * 0.3)
        
        return {
            'overall_score': round(overall_score, 2),
            'dimension_scores': scores,
            'total_rows': len(df),
            'total_columns': len(df.columns),
            'issues': issues,
            'timestamp': datetime.now().isoformat()
        }
    
    @staticmethod
    def detect_column_types(df: pd.DataFrame) -> Dict[str, str]:
        """Intelligently detect and suggest column types."""
        type_map = {}
        
        for col in df.columns:
            non_null = df[col].dropna()
            
            if len(non_null) == 0:
                type_map[col] = 'unknown'
                continue
            
            # Try to infer type
            try:
                pd.to_numeric(non_null)
                if all(isinstance(x, (int, np.integer)) for x in non_null[:10]):
                    type_map[col] = 'integer'
                else:
                    type_map[col] = 'decimal'
            except:
                try:
                    pd.to_datetime(non_null)
                    type_map[col] = 'datetime'
                except:
                    if all(isinstance(x, bool) for x in non_null[:10]):
                        type_map[col] = 'boolean'
                    else:
                        type_map[col] = 'text'
        
        return type_map


class StatisticalAnalysisService:
    """Service for statistical analysis and insights."""
    
    @staticmethod
    def analyze_statistics(df: pd.DataFrame) -> Dict[str, Any]:
        """Generate comprehensive statistical analysis."""
        results = {
            'descriptive_stats': {},
            'distributions': {},
            'correlations': {},
            'outliers': {},
            'trends': {}
        }
        
        # Descriptive statistics
        for col in df.select_dtypes(include=[np.number]).columns:
            results['descriptive_stats'][col] = {
                'mean': float(df[col].mean()),
                'median': float(df[col].median()),
                'std': float(df[col].std()),
                'min': float(df[col].min()),
                'max': float(df[col].max()),
                'q1': float(df[col].quantile(0.25)),
                'q3': float(df[col].quantile(0.75)),
                'skewness': float(stats.skew(df[col].dropna())),
                'kurtosis': float(stats.kurtosis(df[col].dropna()))
            }
        
        # Distribution shape
        for col in df.select_dtypes(include=[np.number]).columns:
            skewness = stats.skew(df[col].dropna())
            if abs(skewness) > 1:
                distribution = 'Highly skewed'
            elif abs(skewness) > 0.5:
                distribution = 'Moderately skewed'
            else:
                distribution = 'Approximately normal'
            
            results['distributions'][col] = {
                'shape': distribution,
                'skewness_value': float(skewness)
            }
        
        # Correlations
        numeric_df = df.select_dtypes(include=[np.number])
        if len(numeric_df.columns) > 1:
            corr_matrix = numeric_df.corr()
            strong_correlations = []
            
            for i in range(len(corr_matrix.columns)):
                for j in range(i + 1, len(corr_matrix.columns)):
                    corr_value = corr_matrix.iloc[i, j]
                    if abs(corr_value) > 0.7:
                        strong_correlations.append({
                            'var1': corr_matrix.columns[i],
                            'var2': corr_matrix.columns[j],
                            'correlation': float(corr_value)
                        })
            
            results['correlations'] = {
                'strong_correlations': strong_correlations,
                'correlation_matrix': corr_matrix.to_dict()
            }
        
        # Outlier detection
        for col in df.select_dtypes(include=[np.number]).columns:
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            outliers = df[(df[col] < Q1 - 1.5 * IQR) | (df[col] > Q3 + 1.5 * IQR)]
            
            if len(outliers) > 0:
                results['outliers'][col] = {
                    'count': len(outliers),
                    'percentage': float(len(outliers) / len(df) * 100),
                    'threshold_lower': float(Q1 - 1.5 * IQR),
                    'threshold_upper': float(Q3 + 1.5 * IQR)
                }
        
        return results


class BehavioralAnalysisService:
    """Service for behavioral and business analytics."""
    
    @staticmethod
    def rfm_analysis(df: pd.DataFrame, date_col: str, value_col: str, 
                    customer_col: str = None) -> Dict[str, Any]:
        """
        Recency, Frequency, Monetary analysis.
        Segments customers by value and engagement.
        """
        try:
            df[date_col] = pd.to_datetime(df[date_col])
            current_date = df[date_col].max()
            
            if customer_col:
                rfm = df.groupby(customer_col).agg({
                    date_col: lambda x: (current_date - x.max()).days,
                    value_col: ['count', 'sum']
                }).reset_index()
                rfm.columns = ['customer', 'recency', 'frequency', 'monetary']
            else:
                rfm = df.groupby(df.index // 100).agg({
                    date_col: lambda x: (current_date - x.max()).days,
                    value_col: ['count', 'sum']
                }).reset_index()
                rfm.columns = ['segment', 'recency', 'frequency', 'monetary']
            
            # Segment into quartiles
            rfm['R_score'] = pd.qcut(rfm['recency'], 4, labels=[4, 3, 2, 1], duplicates='drop')
            rfm['F_score'] = pd.qcut(rfm['frequency'].rank(method='first'), 4, labels=[1, 2, 3, 4], duplicates='drop')
            rfm['M_score'] = pd.qcut(rfm['monetary'], 4, labels=[1, 2, 3, 4], duplicates='drop')
            
            return {
                'rfm_segments': rfm.to_dict(orient='records'),
                'summary': {
                    'avg_recency': float(rfm['recency'].mean()),
                    'avg_frequency': float(rfm['frequency'].mean()),
                    'avg_monetary': float(rfm['monetary'].mean())
                }
            }
        except Exception as e:
            logger.error(f"RFM analysis error: {e}")
            return {'error': str(e)}
    
    @staticmethod
    def segmentation(df: pd.DataFrame, n_clusters: int = 5) -> Dict[str, Any]:
        """K-means customer/entity segmentation."""
        try:
            numeric_df = df.select_dtypes(include=[np.number])
            
            if len(numeric_df.columns) == 0:
                return {'error': 'No numeric columns for segmentation'}
            
            # Normalize
            scaler = StandardScaler()
            scaled_data = scaler.fit_transform(numeric_df)
            
            # Cluster
            kmeans = KMeans(n_clusters=min(n_clusters, len(df)), random_state=42)
            clusters = kmeans.fit_predict(scaled_data)
            
            df['segment'] = clusters
            
            return {
                'segments': df.groupby('segment').size().to_dict(),
                'segment_stats': df.groupby('segment').agg({
                    col: ['mean', 'count'] for col in numeric_df.columns
                }).to_dict()
            }
        except Exception as e:
            logger.error(f"Segmentation error: {e}")
            return {'error': str(e)}


class PatternAnalysisService:
    """Service for pattern and trend detection."""
    
    @staticmethod
    def detect_trends(df: pd.DataFrame, date_col: str, value_col: str) -> Dict[str, Any]:
        """Detect trends in time-series data."""
        try:
            df[date_col] = pd.to_datetime(df[date_col])
            time_series = df.groupby(date_col)[value_col].sum().sort_index()
            
            # Simple linear regression
            x = np.arange(len(time_series))
            y = time_series.values
            slope, intercept = np.polyfit(x, y, 1)
            
            trend_direction = 'INCREASING' if slope > 0 else 'DECREASING'
            trend_strength = abs(slope) / (np.mean(y) + 1e-10)
            
            # Moving average
            ma_7 = time_series.rolling(window=7, min_periods=1).mean()
            ma_30 = time_series.rolling(window=30, min_periods=1).mean()
            
            return {
                'trend': trend_direction,
                'trend_strength': float(trend_strength),
                'slope': float(slope),
                'recent_value': float(time_series.iloc[-1]),
                'previous_value': float(time_series.iloc[-2]) if len(time_series) > 1 else None,
                'change_pct': float(((time_series.iloc[-1] - time_series.iloc[-2]) / time_series.iloc[-2] * 100) if len(time_series) > 1 else 0),
                'moving_averages': {
                    '7_day': float(ma_7.iloc[-1]),
                    '30_day': float(ma_30.iloc[-1])
                }
            }
        except Exception as e:
            logger.error(f"Trend detection error: {e}")
            return {'error': str(e)}
    
    @staticmethod
    def detect_seasonality(df: pd.DataFrame, date_col: str, value_col: str) -> Dict[str, Any]:
        """Detect seasonal patterns."""
        try:
            df[date_col] = pd.to_datetime(df[date_col])
            
            # Extract seasonal features
            df['month'] = df[date_col].dt.month
            df['quarter'] = df[date_col].dt.quarter
            df['day_of_week'] = df[date_col].dt.dayofweek
            
            # Monthly seasonality
            monthly_pattern = df.groupby('month')[value_col].mean()
            
            # Quarterly seasonality
            quarterly_pattern = df.groupby('quarter')[value_col].mean()
            
            # Weekly pattern
            weekly_pattern = df.groupby('day_of_week')[value_col].mean()
            
            return {
                'monthly_pattern': monthly_pattern.to_dict(),
                'quarterly_pattern': quarterly_pattern.to_dict(),
                'weekly_pattern': weekly_pattern.to_dict(),
                'strongest_pattern': 'Monthly' if monthly_pattern.std() > quarterly_pattern.std() else 'Quarterly'
            }
        except Exception as e:
            logger.error(f"Seasonality detection error: {e}")
            return {'error': str(e)}


class AIInsightService:
    """Service for generating AI-powered insights from analysis."""
    
    def __init__(self, llm_service):
        self.llm = llm_service
    
    def generate_finding(self, analysis_type: str, analysis_data: Dict, 
                        dataset_context: str) -> Dict[str, Any]:
        """Generate a finding using LLM."""
        
        prompt = f"""
        Based on the following {analysis_type} analysis of dataset '{dataset_context}',
        generate a concise, actionable insight.
        
        Analysis Data:
        {json.dumps(analysis_data, indent=2)}
        
        Please provide:
        1. A clear, one-line finding title
        2. A 2-3 sentence explanation
        3. Business impact (brief)
        4. 2-3 actionable recommendations
        
        Format as JSON with keys: title, explanation, impact, recommendations
        """
        
        try:
            response = self.llm.generate(prompt)
            insight = json.loads(response)
            
            return {
                'title': insight.get('title', 'Finding'),
                'description': insight.get('explanation', ''),
                'estimated_impact': insight.get('impact', ''),
                'recommendations': insight.get('recommendations', []),
                'confidence': 0.85,  # Base confidence on data quality
                'details': analysis_data
            }
        except Exception as e:
            logger.error(f"Insight generation error: {e}")
            return {
                'error': str(e),
                'details': analysis_data
            }
    
    def generate_recommendations(self, findings: List[Dict]) -> List[str]:
        """Generate actionable recommendations from findings."""
        
        recommendations = []
        
        for finding in findings:
            if 'recommendations' in finding:
                recommendations.extend(finding['recommendations'])
        
        return list(set(recommendations))[:10]  # Top 10 unique recs


class ReportGenerationService:
    """Service for generating reports in various formats."""
    
    @staticmethod
    def generate_summary_report(pipeline_run, analysis_result) -> Dict[str, Any]:
        """Generate a summary report."""
        
        findings = analysis_result.pipeline_run.findings.all()
        
        report = {
            'title': f"Analysis Report - {pipeline_run.pipeline.name}",
            'generated_at': datetime.now().isoformat(),
            'dataset': pipeline_run.pipeline.dataset.name,
            'rows_analyzed': pipeline_run.rows_processed,
            'duration_minutes': pipeline_run.duration_seconds / 60,
            
            'executive_summary': {
                'data_quality_score': analysis_result.summary.get('data_quality_score', 0),
                'total_findings': len(findings),
                'critical_issues': findings.filter(severity='critical').count(),
                'high_priority': findings.filter(severity='high').count(),
            },
            
            'key_findings': [
                {
                    'title': f.title,
                    'severity': f.severity,
                    'description': f.description,
                    'recommendations': f.recommendations
                }
                for f in findings[:10]
            ],
            
            'recommendations': [
                rec for finding in findings 
                for rec in finding.recommendations
            ][:5],
            
            'performance_metrics': {
                'analysis_time': pipeline_run.duration_seconds,
                'tokens_used': pipeline_run.tokens_used,
                'estimated_cost': float(pipeline_run.estimated_cost),
            }
        }
        
        return report
    
    @staticmethod
    def generate_html_report(summary_report: Dict) -> str:
        """Generate HTML report from summary."""
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>{summary_report['title']}</title>
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial;
                    color: #333;
                    line-height: 1.6;
                    max-width: 1000px;
                    margin: 0 auto;
                    padding: 20px;
                }}
                h1, h2 {{ color: #2c3e50; }}
                .metric-box {{
                    background: #f8f9fa;
                    border-left: 4px solid #3498db;
                    padding: 15px;
                    margin: 10px 0;
                    border-radius: 4px;
                }}
                .finding {{
                    background: white;
                    border: 1px solid #e0e0e0;
                    padding: 15px;
                    margin: 10px 0;
                    border-radius: 4px;
                }}
                .severity-critical {{ color: #e74c3c; font-weight: bold; }}
                .severity-high {{ color: #e67e22; font-weight: bold; }}
                .severity-medium {{ color: #f39c12; }}
                .severity-low {{ color: #27ae60; }}
            </style>
        </head>
        <body>
            <h1>{summary_report['title']}</h1>
            <p>Generated: {summary_report['generated_at']}</p>
            <p>Dataset: {summary_report['dataset']}</p>
            
            <h2>Executive Summary</h2>
            <div class="metric-box">
                <p>Data Quality Score: {summary_report['executive_summary']['data_quality_score']:.1f}/100</p>
                <p>Total Findings: {summary_report['executive_summary']['total_findings']}</p>
                <p>Critical Issues: {summary_report['executive_summary']['critical_issues']}</p>
                <p>High Priority: {summary_report['executive_summary']['high_priority']}</p>
            </div>
            
            <h2>Key Findings</h2>
        """
        
        for finding in summary_report['key_findings']:
            html += f"""
            <div class="finding">
                <h3>{finding['title']}</h3>
                <p class="severity-{finding['severity']}">Severity: {finding['severity'].upper()}</p>
                <p>{finding['description']}</p>
                <p><strong>Recommendations:</strong></p>
                <ul>
        """
            for rec in finding['recommendations']:
                html += f"<li>{rec}</li>"
            html += "</ul></div>"
        
        html += "</body></html>"
        
        return html
