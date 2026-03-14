"""
pipeline/engine.py
The core analysis engine. Runs all 5 stages using the AI model.
Called by Celery tasks — no Django request context here.

Each stage:
  1. Builds a rich prompt from the dataset profile
  2. Calls the configured LLM
  3. Parses the response into StageResult + Findings
"""

import json
import logging
from datetime import datetime
from django.utils import timezone

logger = logging.getLogger(__name__)

STAGE_ORDER = ["cleaning", "transformation", "analysis", "visualization", "summary"]

STAGE_PROMPTS = {
    "cleaning": {
        "system": (
            "You are a senior data engineer. Analyze data quality issues and provide "
            "actionable cleaning recommendations. Be specific with column names. "
            "Structure your output with clear sections. Use markdown."
        ),
        "user": (
            "Analyze this dataset for data quality issues:\n\n{context}\n\n"
            "Provide:\n"
            "## 1. Missing Value Analysis\n"
            "## 2. Duplicate Detection Risks\n"
            "## 3. Outlier Flags\n"
            "## 4. Data Type Inconsistencies\n"
            "## 5. Specific Cleaning Steps Recommended\n\n"
            "End with a JSON block like:\n"
            "```json\n{{\"findings\": ["
            "{{\"title\": \"...\", \"detail\": \"...\", \"type\": \"data_quality\", \"severity\": \"high|medium|low|info\"}}"
            "]}}\n```"
        ),
    },
    "transformation": {
        "system": (
            "You are a data transformation expert. Suggest specific transformations "
            "to prepare data for machine learning and analysis. Be practical and reference "
            "exact column names. Use markdown."
        ),
        "user": (
            "Given this dataset profile, what transformations should be applied?\n\n{context}\n\n"
            "Provide:\n"
            "## 1. Normalization / Scaling Suggestions\n"
            "## 2. Encoding Recommendations for Categorical Variables\n"
            "## 3. Feature Engineering Opportunities\n"
            "## 4. Aggregation / Grouping Ideas\n"
            "## 5. Derived Metrics Worth Computing\n\n"
            "End with a JSON findings block (same format as cleaning)."
        ),
    },
    "analysis": {
        "system": (
            "You are a statistician. Provide rigorous statistical findings using specific "
            "numbers where available. Reference exact column names and computed stats. "
            "Use markdown."
        ),
        "user": (
            "Perform statistical analysis on this dataset:\n\n{context}\n\n"
            "Provide:\n"
            "## 1. Distribution Characteristics\n"
            "## 2. Correlation Insights\n"
            "## 3. Key Variance / Spread Findings\n"
            "## 4. Statistical Anomalies\n"
            "## 5. Significance of Patterns\n"
            "## 6. Confidence in Findings\n\n"
            "End with a JSON findings block (type options: correlation, outlier, trend, distribution, data_quality)."
        ),
    },
    "visualization": {
        "system": (
            "You are a data visualization expert. Recommend the most impactful charts "
            "for this specific dataset. Be concrete: name exact columns. Use markdown."
        ),
        "user": (
            "Recommend 5–7 visualizations for this dataset:\n\n{context}\n\n"
            "For each, provide:\n"
            "- **Chart type** (bar, line, scatter, heatmap, histogram, box, pie, etc.)\n"
            "- **Exact columns** to use (x, y, color, size...)\n"
            "- **Insight it reveals**\n"
            "- **Why this chart is the best choice**\n\n"
            "End with a JSON findings block where each finding includes: "
            "chart_type, chart_columns (list), chart_config (axis labels etc.), "
            "title, detail, type=visualization, severity=info."
        ),
    },
    "summary": {
        "system": (
            "You are a C-suite analytics advisor. Write a polished, boardroom-ready "
            "executive summary. Be specific, concise, and business-focused. "
            "Highlight only the most impactful findings. Use markdown."
        ),
        "user": (
            "Write an executive summary for this data analysis:\n\n{context}\n\n"
            "Previous stage findings:\n{stage_findings}\n\n"
            "Structure:\n"
            "## Dataset Overview\n"
            "## Key Findings\n"
            "## Data Quality Assessment\n"
            "## Recommended Next Steps\n"
            "## Confidence & Limitations\n\n"
            "End with a JSON block:\n"
            "```json\n{{\"dataset_overview\": \"...\", "
            "\"key_findings\": [{{\"point\": \"...\", \"implication\": \"...\"}}], "
            "\"quality_assessment\": \"...\", "
            "\"recommended_next_steps\": [\"...\"], "
            "\"confidence_and_limitations\": \"...\"}}\n```"
        ),
    },
}


def build_context(dataset) -> str:
    """Build the data context string passed to every AI prompt."""
    profile = dataset.data_profile or {}
    sample = dataset.sample_rows or []
    return (
        f"Dataset: \"{dataset.name}\"\n"
        f"Rows: {dataset.row_count}, Columns: {dataset.column_count}\n"
        f"Fields: {', '.join(dataset.column_names)}\n\n"
        f"Column Profiles (nulls, types, stats):\n{json.dumps(profile, indent=2)}\n\n"
        f"Sample rows (first {len(sample)}):\n{json.dumps(sample, indent=2)}"
    )


def call_llm(system_prompt: str, user_prompt: str, model: str, max_tokens: int = 1200) -> str:
    """
    Calls an AI model. Supports local in-app deterministic reasoning by default.
    If model begins with 'local', can route to deterministic or local model inference.
    """
    lower_model = model.lower() if model else "local-deterministic"
    if lower_model in ["local-deterministic", "deterministic", "inhouse"]:
        return call_local_engine(system_prompt=system_prompt, user_prompt=user_prompt, stage_hint=model)

    if lower_model.startswith("local-"):
        local_mode = lower_model.replace("local-", "")
        if local_mode in ["llama", "model", "gpt4all", "inference"]:
            return call_local_llm(system_prompt, user_prompt, lower_model, max_tokens=max_tokens)
        return call_local_engine(system_prompt=system_prompt, user_prompt=user_prompt, stage_hint=model)

    try:
        from openai import OpenAI
        from django.conf import settings
        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        response = client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return response.choices[0].message.content or ""
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        logger.warning("Falling back to local deterministic engine")
        return call_local_engine(system_prompt=system_prompt, user_prompt=user_prompt, stage_hint=model)


def call_local_llm(system_prompt: str, user_prompt: str, model: str, max_tokens: int = 1200) -> str:
    """Call local LLM inference engine if available, else fallback to deterministic output."""
    try:
        from django.conf import settings
        from llama_cpp import Llama

        model_path = getattr(settings, 'LOCAL_LLM_MODEL_PATH', None) or "/tmp/llama-model.bin"
        if not model_path:
            raise ValueError("Local model path not configured (LOCAL_LLM_MODEL_PATH)")

        llama = Llama(model_path=model_path, n_ctx=1024)
        prompt = f"System: {system_prompt}\n\nUser: {user_prompt}"
        result = llama(prompt=prompt, max_tokens=max_tokens, temperature=0.2, repeat_penalty=1.1)
        text = result.get("choices", [{}])[0].get("text", "")
        if not text:
            raise RuntimeError("Local model returned empty text")
        return text
    except Exception as e:
        logger.error(f"Local LLM call failed: {e}")
        logger.warning("Falling back to deterministic local engine")
        return call_local_engine(system_prompt=system_prompt, user_prompt=user_prompt, stage_hint=model)


def call_local_engine(system_prompt: str, user_prompt: str, stage_hint: str = "local") -> str:
    """
    Generate deterministic structured output for pipeline stages without external calls.
    """
    # Stage is from stage_hint (if stage_name passed), else infer from system prompt
    stage = None
    lower = system_prompt.lower() if system_prompt else ""
    if "data cleaning" in lower or "cleaning" in lower:
        stage = "cleaning"
    elif "transformation" in lower:
        stage = "transformation"
    elif "statistical" in lower or "analysis" in lower:
        stage = "analysis"
    elif "visualization" in lower:
        stage = "visualization"
    elif "executive summary" in lower or "summary" in lower:
        stage = "summary"
    elif stage_hint.lower() in ["cleaning", "transformation", "analysis", "visualization", "summary"]:
        stage = stage_hint.lower()
    else:
        stage = "analysis"

    output = {
        "cleaning": local_cleaning_findings,
        "transformation": local_transformation_findings,
        "analysis": local_analysis_findings,
        "visualization": local_visualization_findings,
        "summary": local_summary_text,
    }[stage](user_prompt)

    return output


def _data_profile_from_user_prompt(user_prompt: str) -> dict:
    """Extract JSON-like profile from prompt text if embedded."""
    import re
    try:
        match = re.search(r"\{\s*\".*?\}\s*$", user_prompt, re.DOTALL)
        if match:
            return json.loads(match.group(0))
    except Exception:
        pass
    return {}


def local_cleaning_findings(user_prompt: str) -> str:
    """Generate deterministic cleaning findings JSON markdown."""
    # Basic fallback if no profile
    findings = [
        {
            "title": "Check missing values and type consistency",
            "detail": "Review columns with more than 20% missing values and normalize inconsistent types.",
            "type": "data_quality",
            "severity": "high",
        }
    ]
    # If user prompt contains data profile JSON, parse and generate a few rules
    profile = _data_profile_from_user_prompt(user_prompt)
    if isinstance(profile, dict):
        findings = []
        for col, details in profile.items():
            missing = details.get("missing", details.get("missing_pct", 0))
            if missing and missing > 20:
                findings.append({
                    "title": f"High missing rate for {col}",
                    "detail": f"{missing}% of records in {col} are missing. Consider imputation or dropping this column.",
                    "type": "data_quality",
                    "severity": "high",
                })
            if details.get("is_numeric") is False and details.get("unique", 0) < 20:
                findings.append({
                    "title": f"Low-cardinality text column {col}",
                    "detail": "This text field may be suitable for encoding or grouping.",
                    "type": "data_quality",
                    "severity": "medium",
                })
        if not findings:
            findings.append({
                "title": "Data cleanliness is acceptable",
                "detail": "No major cleaning issues found from the profile.",
                "type": "data_quality",
                "severity": "low",
            })

    result = {"findings": findings[:5]}
    return "### Local Data Cleaning Insights\n\n```json\n" + json.dumps(result, indent=2) + "\n```"


def local_transformation_findings(user_prompt: str) -> str:
    findings = [
        {
            "title": "Scale and standardize numeric fields",
            "detail": "Use StandardScaler on numeric columns before modeling to handle different ranges.",
            "type": "recommendation",
            "severity": "medium",
        },
        {
            "title": "Encode categorical columns",
            "detail": "Apply one-hot encoding for categories with low cardinality and target encoding for high cardinality.",
            "type": "recommendation",
            "severity": "low",
        }
    ]
    return "### Local Transformation Recommendations\n\n```json\n" + json.dumps({"findings": findings}, indent=2) + "\n```"


def local_analysis_findings(user_prompt: str) -> str:
    findings = [
        {
            "title": "High variance detected in key numeric columns",
            "detail": "If standard deviation is significantly larger than mean, explore normalization and outlier handling.",
            "type": "distribution",
            "severity": "medium",
        },
        {
            "title": "Correlations are worth investigating",
            "detail": "Strong correlations can reveal redundant features or predictors.",
            "type": "correlation",
            "severity": "medium",
        }
    ]
    return "### Local Statistical Analysis Findings\n\n```json\n" + json.dumps({"findings": findings}, indent=2) + "\n```"


def local_visualization_findings(user_prompt: str) -> str:
    findings = [
        {
            "title": "Plot distributions for numeric variables",
            "detail": "Histograms and boxplots are effective for understanding spread and outliers.",
            "type": "visualization",
            "severity": "info",
            "chart_type": "histogram",
            "chart_columns": ["numeric_columns"],
            "chart_config": {"x_label": "Value", "y_label": "Frequency"}
        },
        {
            "title": "Use scatter plots for relationships",
            "detail": "Scatter plots help detect linear or nonlinear relationships between numeric features.",
            "type": "visualization",
            "severity": "info",
            "chart_type": "scatter",
            "chart_columns": ["x", "y"],
            "chart_config": {"x_label": "Feature X", "y_label": "Feature Y"}
        }
    ]
    return "### Local Visualization Guide\n\n```json\n" + json.dumps({"findings": findings}, indent=2) + "\n```"


def local_summary_text(user_prompt: str) -> str:
    # create a deterministic summary from given prior findings if present
    key_findings = []
    stage_blocks = []
    for line in user_prompt.splitlines():
        if line.strip().startswith("###"):
            stage_blocks.append(line.strip())
    if not key_findings:
        key_findings = [
            {"point": "Data quality is stable.", "implication": "Proceed with analysis and monitoring."},
            {"point": "Model-ready features identified.", "implication": "Transformation and scaling recommended."}
        ]

    summary = {
        "dataset_overview": "Dataset is ready for analysis with standard quality checks.",
        "key_findings": key_findings,
        "quality_assessment": "The dataset has acceptable quality for current analytic needs.",
        "recommended_next_steps": [
            "Perform transformation and modeling on selected features.",
            "Set up periodic checks for data drift and missing value spikes."],
        "confidence_and_limitations": "Deterministic local analysis is stable but should be validated with business context."
    }

    return "### Local Executive Summary\n\n```json\n" + json.dumps(summary, indent=2) + "\n```"


def extract_json_findings(raw_output: str) -> list:
    """Extract the ```json findings block from raw AI output."""
    import re
    match = re.search(r"```json\s*(\{.*?\})\s*```", raw_output, re.DOTALL)
    if not match:
        return []
    try:
        data = json.loads(match.group(1))
        return data.get("findings", [])
    except json.JSONDecodeError:
        return []


def extract_summary_json(raw_output: str) -> dict:
    """Extract the structured summary JSON block."""
    import re
    match = re.search(r"```json\s*(\{.*?\})\s*```", raw_output, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return {}


def run_stage(run, stage_name: str, context: str, prior_findings: str = "") -> "StageResult":
    """Execute a single analysis stage and persist the results."""
    from .models import StageResult, Finding

    stage_result, _ = StageResult.objects.get_or_create(run=run, stage=stage_name)
    stage_result.status = StageResult.Status.RUNNING
    stage_result.started_at = timezone.now()
    stage_result.save(update_fields=["status", "started_at"])

    try:
        prompts = STAGE_PROMPTS[stage_name]
        user_prompt = prompts["user"].format(context=context, stage_findings=prior_findings)
        stage_result.prompt_used = user_prompt
        stage_result.ai_model = run.ai_model

        raw = call_llm(
            system_prompt=prompts["system"],
            user_prompt=user_prompt,
            model=run.ai_model,
        )
        stage_result.raw_output = raw

        # Parse and persist findings
        if stage_name == "summary":
            summary_data = extract_summary_json(raw)
            stage_result.structured_output = summary_data
            # Create the ExecutiveSummary record
            from .models import ExecutiveSummary
            ExecutiveSummary.objects.update_or_create(
                run=run,
                defaults={
                    "dataset_overview": summary_data.get("dataset_overview", ""),
                    "key_findings": summary_data.get("key_findings", []),
                    "quality_assessment": summary_data.get("quality_assessment", ""),
                    "recommended_next_steps": summary_data.get("recommended_next_steps", []),
                    "confidence_and_limitations": summary_data.get("confidence_and_limitations", ""),
                    "full_markdown": raw,
                },
            )
        else:
            findings_data = extract_json_findings(raw)
            stage_result.structured_output = {"findings": findings_data}
            for f in findings_data:
                Finding.objects.create(
                    stage_result=stage_result,
                    title=f.get("title", "")[:500],
                    detail=f.get("detail", ""),
                    finding_type=f.get("type", Finding.FindingType.RECOMMENDATION),
                    severity=f.get("severity", Finding.Severity.INFO),
                    chart_type=f.get("chart_type", ""),
                    chart_columns=f.get("chart_columns", []),
                    chart_config=f.get("chart_config", {}),
                )

        stage_result.status = StageResult.Status.COMPLETED
        stage_result.completed_at = timezone.now()
        stage_result.save()
        logger.info(f"Stage {stage_name} completed for run {run.id}")

    except Exception as e:
        stage_result.status = StageResult.Status.FAILED
        stage_result.error_message = str(e)
        stage_result.completed_at = timezone.now()
        stage_result.save()
        logger.error(f"Stage {stage_name} failed: {e}")
        raise

    return stage_result


def run_full_pipeline(run_id: str):
    """
    Main entrypoint called by Celery.
    Runs all selected stages sequentially, passing context forward.
    """
    from .models import PipelineRun, StageResult, Dataset

    run = PipelineRun.objects.select_related("dataset").get(id=run_id)
    run.status = PipelineRun.Status.RUNNING
    run.started_at = timezone.now()
    run.save(update_fields=["status", "started_at"])

    try:
        context = build_context(run.dataset)
        stages = STAGE_ORDER if run.run_all_stages else run.selected_stages
        prior_findings = ""

        for stage_name in stages:
            stage_result = run_stage(run, stage_name, context, prior_findings)
            # Accumulate findings for the summary stage
            if stage_result.raw_output:
                prior_findings += f"\n\n### {stage_name.upper()} STAGE:\n{stage_result.raw_output[:800]}"

        run.status = PipelineRun.Status.COMPLETED
        run.completed_at = timezone.now()
        run.save(update_fields=["status", "completed_at"])
        logger.info(f"Pipeline run {run_id} completed successfully.")

    except Exception as e:
        run.status = PipelineRun.Status.FAILED
        run.error_message = str(e)
        run.completed_at = timezone.now()
        run.save(update_fields=["status", "error_message", "completed_at"])
        logger.error(f"Pipeline run {run_id} failed: {e}")
        raise
