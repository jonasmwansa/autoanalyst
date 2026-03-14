"""
DATASET UPLOAD INTEGRATION EXAMPLE
Demonstrates how to integrate file versioning with the Dataset module.
"""

# ============================================================================
# STEP 1: Update Dataset Model
# ============================================================================

# File: backend/pipeline/models.py

"""
Original Dataset model (partial):

class Dataset(BaseModel):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    data_source = models.OneToOneField(DataSource, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=StatusChoices)

ADD THIS:

from core.file_models import FileVersion

class Dataset(BaseModel):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    data_source = models.OneToOneField(DataSource, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=StatusChoices)
    
    # Add relation to current file version
    current_file_version = models.ForeignKey(
        FileVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='datasets'
    )
    
    # Metadata
    row_count = models.PositiveIntegerField(null=True, blank=True)
    column_count = models.PositiveIntegerField(null=True, blank=True)
    columns_info = models.JSONField(default=dict)  # Store column types, nullability
    
    def get_latest_file(self):
        '''Get latest file version for this dataset'''
        from core.file_services import FileStorageService
        return FileStorageService.get_latest_version('dataset', str(self.id))
    
    def get_all_files(self):
        '''Get all file versions for this dataset'''
        from core.file_services import FileStorageService
        return FileStorageService.get_all_versions('dataset', str(self.id))
"""

# ============================================================================
# STEP 2: Create Dataset File Upload View
# ============================================================================

# File: backend/pipeline/views.py

"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from core.file_services import FileStorageService
from core.file_models import FileVersion
from pipeline.models import Dataset
from pipeline.serializers import DatasetSerializer

class DatasetViewSet(viewsets.ModelViewSet):
    queryset = Dataset.objects.all()
    serializer_class = DatasetSerializer
    permission_classes = [IsAuthenticated]
    
    @action(detail=True, methods=['post'], parser_classes=[MultiPartParser, FormParser])
    def upload_file(self, request, pk=None):
        '''
        Upload a new file version for a dataset.
        
        POST /api/datasets/{id}/upload_file/
        
        Parameters:
            file: CSV/Excel file to upload
            description: Optional file description
        '''
        dataset = self.get_object()
        
        if 'file' not in request.FILES:
            return Response(
                {'error': 'No file provided'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        file_obj = request.FILES['file']
        
        try:
            # Detect file type and get row/column count
            row_count, column_count, columns_info = self._analyze_file(file_obj)
            
            # Save with file versioning
            file_version = FileStorageService.save_file(
                file_obj=file_obj,
                content_type='dataset',
                object_id=str(dataset.id),
                uploaded_by=request.user,
                description=request.data.get('description', ''),
                row_count=row_count,
                column_count=column_count,
                analysis_metadata={
                    'columns': columns_info,
                    'uploaded_at': timezone.now().isoformat()
                }
            )
            
            # Update dataset with current file version
            dataset.current_file_version = file_version
            dataset.row_count = row_count
            dataset.column_count = column_count
            dataset.columns_info = columns_info
            dataset.save()
            
            return Response({
                'message': 'File uploaded successfully',
                'file_id': file_version.id,
                'version': file_version.version_number,
                'rows': row_count,
                'columns': column_count,
                'download_url': file_version.get_download_url()
            }, status=status.HTTP_201_CREATED)
        
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def file_versions(self, request, pk=None):
        '''
        Get all file versions for a dataset.
        
        GET /api/datasets/{id}/file_versions/
        '''
        dataset = self.get_object()
        versions = dataset.get_all_files()
        
        from core.file_serializers import FileVersionListSerializer
        serializer = FileVersionListSerializer(versions, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def restore_file(self, request, pk=None):
        '''
        Restore a previous file version for a dataset.
        
        POST /api/datasets/{id}/restore_file/
        
        Parameters:
            file_version_id: ID of the version to restore
        '''
        dataset = self.get_object()
        file_version_id = request.data.get('file_version_id')
        
        if not file_version_id:
            return Response(
                {'error': 'file_version_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from core.file_services import FileStorageService
            
            restored = FileStorageService.restore_version(
                file_version_id=file_version_id,
                restored_by=request.user
            )
            
            # Update dataset current version
            dataset.current_file_version = restored
            dataset.save()
            
            return Response({
                'message': f'Restored to version {restored.version_number}',
                'file_id': restored.id,
                'version': restored.version_number
            })
        
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def download_file(self, request, pk=None):
        '''
        Download current file version for a dataset.
        
        GET /api/datasets/{id}/download_file/
        '''
        dataset = self.get_object()
        file_version = dataset.get_latest_file()
        
        if not file_version:
            return Response(
                {'error': 'No file version found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        from django.http import FileResponse
        
        file_obj = open(file_version.full_path, 'rb')
        response = FileResponse(file_obj)
        response['Content-Disposition'] = f'attachment; filename="{file_version.original_filename}"'
        
        return response
    
    @staticmethod
    def _analyze_file(file_obj):
        '''
        Analyze CSV/Excel file to get row and column counts.
        '''
        import pandas as pd
        from io import BytesIO
        
        # Read file into memory
        file_obj.seek(0)
        file_bytes = BytesIO(file_obj.read())
        
        # Detect format
        filename = file_obj.name
        if filename.endswith('.csv'):
            df = pd.read_csv(file_bytes)
        elif filename.endswith(('.xls', '.xlsx')):
            df = pd.read_excel(file_bytes)
        else:
            raise ValueError(f"Unsupported file format: {filename}")
        
        # Get metadata
        row_count = len(df)
        column_count = len(df.columns)
        columns_info = {
            'names': df.columns.tolist(),
            'types': {col: str(df[col].dtype) for col in df.columns},
            'null_counts': {col: int(df[col].isna().sum()) for col in df.columns}
        }
        
        return row_count, column_count, columns_info
"""

# ============================================================================
# STEP 3: Update Dataset Serializer
# ============================================================================

# File: backend/pipeline/serializers.py

"""
from rest_framework import serializers
from pipeline.models import Dataset
from core.file_serializers import FileVersionSerializer

class DatasetSerializer(serializers.ModelSerializer):
    current_file = serializers.SerializerMethodField()
    file_versions = serializers.SerializerMethodField()
    
    class Meta:
        model = Dataset
        fields = [
            'id',
            'name',
            'description',
            'status',
            'row_count',
            'column_count',
            'columns_info',
            'current_file_version',
            'current_file',
            'file_versions',
            'created_at',
            'updated_at'
        ]
    
    def get_current_file(self, obj):
        '''Get current file version details'''
        if obj.current_file_version:
            return FileVersionSerializer(obj.current_file_version).data
        return None
    
    def get_file_versions(self, obj):
        '''Get count of all versions'''
        return obj.get_all_files().count()
"""

# ============================================================================
# STEP 4: Update Django URLs
# ============================================================================

# File: backend/pipeline/urls.py

"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from pipeline.views import DatasetViewSet

router = DefaultRouter()
router.register(r'datasets', DatasetViewSet, basename='dataset')

urlpatterns = [
    path('', include(router.urls)),
]

New endpoints:
- POST /api/datasets/{id}/upload_file/
- GET /api/datasets/{id}/file_versions/
- POST /api/datasets/{id}/restore_file/
- GET /api/datasets/{id}/download_file/
"""

# ============================================================================
# STEP 5: Create Celery Task for Pipeline Processing
# ============================================================================

# File: backend/core/tasks.py

"""
from celery import shared_task
from django.core.files.base import ContentFile
from pipeline.models import Dataset, PipelineRun
from core.file_services import FileStorageService
import json
import pandas as pd

@shared_task
def process_dataset_pipeline(dataset_id, pipeline_config):
    '''
    Process a dataset through the pipeline and store results.
    
    1. Load latest dataset file
    2. Run analysis
    3. Store results in version-controlled storage
    '''
    dataset = Dataset.objects.get(id=dataset_id)
    file_version = dataset.get_latest_file()
    
    if not file_version:
        return {'error': 'No file found for dataset'}
    
    try:
        # Load file
        df = pd.read_csv(file_version.full_path)
        
        # Run analysis (placeholder)
        results = {
            'status': 'completed',
            'rows_processed': len(df),
            'columns': df.columns.tolist(),
            'summary': df.describe().to_dict()
        }
        
        # Create pipeline run
        run = PipelineRun.objects.create(
            dataset=dataset,
            status='completed',
            results=results
        )
        
        # Store results file with versioning
        results_json = json.dumps(results)
        results_file = ContentFile(results_json.encode())
        results_file.name = 'results.json'
        
        FileStorageService.save_file(
            file_obj=results_file,
            content_type='pipeline_run',
            object_id=str(run.id),
            uploaded_by=None,
            description=f'Pipeline run results for dataset {dataset.name}',
            analysis_metadata={'source_file_version': file_version.version_number}
        )
        
        return {'status': 'success', 'run_id': run.id}
    
    except Exception as e:
        run = PipelineRun.objects.create(
            dataset=dataset,
            status='failed',
            error=str(e)
        )
        return {'error': str(e), 'run_id': run.id}

@shared_task
def archive_old_datasets(days=365):
    '''Archive file versions for datasets not modified in N days'''
    from django.utils import timezone
    from datetime import timedelta
    
    cutoff = timezone.now() - timedelta(days=days)
    
    old_datasets = Dataset.objects.filter(updated_at__lt=cutoff)
    
    for dataset in old_datasets:
        FileStorageService.auto_archive_old_files(days=days)
    
    return {'datasets_processed': old_datasets.count()}
"""

# ============================================================================
# STEP 6: Frontend Integration Example (React)
# ============================================================================

"""
File: frontend/src/components/dataset/DatasetUpload.jsx

import React, { useState } from 'react';
import api from '../../services/api';

export const DatasetUpload = ({ datasetId, onUploadSuccess }) => {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState(null);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;

    setLoading(true);
    setError(null);
    setProgress(0);

    const formData = new FormData();
    formData.append('file', file);
    formData.append('description', \`Uploaded on \${new Date().toLocaleDateString()}\`);

    try {
      const response = await api.post(
        \`/datasets/\${datasetId}/upload_file/\`,
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          onUploadProgress: (progressEvent) => {
            const percent = Math.round((progressEvent.loaded / progressEvent.total) * 100);
            setProgress(percent);
          }
        }
      );

      onUploadSuccess(response.data);
      setFile(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleUpload} className="dataset-upload">
      <div className="form-group">
        <label htmlFor="file">Upload CSV/Excel File:</label>
        <input
          id="file"
          type="file"
          accept=".csv,.xlsx,.xls"
          onChange={(e) => setFile(e.target.files[0])}
          disabled={loading}
        />
      </div>

      {loading && (
        <div className="progress">
          <div className="progress-bar" style={{ width: \`\${progress}%\` }}>
            {progress}%
          </div>
        </div>
      )}

      <button type="submit" disabled={loading || !file}>
        {loading ? 'Uploading...' : 'Upload Dataset'}
      </button>

      {error && <div className="error">{error}</div>}
    </form>
  );
};

File: frontend/src/components/dataset/DatasetVersions.jsx

import React, { useEffect, useState } from 'react';
import api from '../../services/api';

export const DatasetVersions = ({ datasetId }) => {
  const [versions, setVersions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchVersions = async () => {
      try {
        const response = await api.get(\`/datasets/\${datasetId}/file_versions/\`);
        setVersions(response.data);
      } catch (err) {
        console.error('Failed to fetch versions', err);
      } finally {
        setLoading(false);
      }
    };

    fetchVersions();
  }, [datasetId]);

  const handleRestore = async (versionId) => {
    try {
      await api.post(\`/datasets/\${datasetId}/restore_file/\`, {
        file_version_id: versionId
      });
      alert('Version restored');
      // Refresh list
      window.location.reload();
    } catch (err) {
      alert('Failed to restore: ' + err.message);
    }
  };

  if (loading) return <div>Loading versions...</div>;

  return (
    <div className="dataset-versions">
      <h3>Version History</h3>
      <table>
        <thead>
          <tr>
            <th>Version</th>
            <th>File</th>
            <th>Size</th>
            <th>Rows</th>
            <th>Uploaded</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {versions.map((v) => (
            <tr key={v.id}>
              <td>v{v.version_number}</td>
              <td>{v.original_filename}</td>
              <td>{v.file_size_display}</td>
              <td>{v.row_count || '-'}</td>
              <td>{new Date(v.created_at).toLocaleDateString()}</td>
              <td>
                <a href={v.download_url} download>
                  Download
                </a>
                {!v.is_active && (
                  <button onClick={() => handleRestore(v.id)}>
                    Restore
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
"""

# ============================================================================
# STEP 7: Example API Usage
# ============================================================================

"""
cURL Examples:

1. Upload a new dataset file:
   curl -X POST http://localhost:8000/api/datasets/123/upload_file/ \
     -H "Authorization: Bearer {token}" \
     -F "file=@customers.csv" \
     -F "description=Q1 2024 Customer Data"

2. List all file versions:
   curl http://localhost:8000/api/datasets/123/file_versions/ \
     -H "Authorization: Bearer {token}"

3. Restore a previous version:
   curl -X POST http://localhost:8000/api/datasets/123/restore_file/ \
     -H "Authorization: Bearer {token}" \
     -H "Content-Type: application/json" \
     -d '{"file_version_id": 5}'

4. Download current file:
   curl http://localhost:8000/api/datasets/123/download_file/ \
     -H "Authorization: Bearer {token}" \
     -o dataset.csv

Python Examples:

import requests

token = "your_jwt_token"
headers = {"Authorization": f"Bearer {token}"}

# Upload file
with open('data.csv', 'rb') as f:
    files = {'file': f}
    data = {'description': 'Test data'}
    response = requests.post(
        'http://localhost:8000/api/datasets/123/upload_file/',
        headers=headers,
        files=files,
        data=data
    )
    print(response.json())

# List versions
response = requests.get(
    'http://localhost:8000/api/datasets/123/file_versions/',
    headers=headers
)
for version in response.json():
    print(f"v{version['version_number']}: {version['original_filename']}")

# Restore version
response = requests.post(
    'http://localhost:8000/api/datasets/123/restore_file/',
    headers=headers,
    json={'file_version_id': 5}
)
print(response.json())
"""

print(__doc__)
