import io, os, time, logging
from django.db.models import Avg
import polars as pl
import pandas as pd
from django.http import HttpResponse
from django.conf import settings
from rest_framework import status, generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User, Feedback, CSVSession
from .serializers import UserSerializer, RegisterSerializer, ChangePasswordSerializer, FeedbackSerializer
from .utils.csv_processor import validate_csv, auto_correct_csv

logger = logging.getLogger(__name__)
SESSION_DIR = os.path.join(settings.BASE_DIR, 'csv_sessions')
os.makedirs(SESSION_DIR, exist_ok=True)

def _session_path(user_id, kind):
    return os.path.join(SESSION_DIR, f'user_{user_id}_{kind}.csv')

def _save_df(df, path):
    df.write_csv(path)

def _load_df(path):
    return pl.read_csv(path, infer_schema_length=0, null_values=['','nan','None','NULL'])

def _read_file(file):
    name = file.name.lower()
    content = file.read()
    if name.endswith('.csv'):
        return pl.read_csv(io.BytesIO(content), infer_schema_length=0, null_values=['','nan','None','NULL'], ignore_errors=True)
    elif name.endswith(('.xlsx','.xls','.ods')):
        engine = 'odf' if name.endswith('.ods') else 'openpyxl'
        pdf = pd.read_excel(io.BytesIO(content), engine=engine, dtype=str).fillna('')
        for col in pdf.columns:
            if any(k in col.lower() for k in ('date','dob','birth','created','updated')):
                try:
                    pdf[col] = pd.to_datetime(pdf[col], errors='coerce').dt.strftime('%Y-%m-%d')
                    pdf[col] = pdf[col].replace('NaT','')
                except: pass
        df = pl.from_pandas(pdf)
        return df.with_columns([pl.when(pl.col(c)=='').then(None).otherwise(pl.col(c)).alias(c) for c in df.columns])
    raise ValueError(f'Unsupported file: {file.name}')

def _preview(df, n=5):
    return df.head(n).fill_null('').to_dicts()

def _row_dict(df, idx):
    row = df.row(idx, named=True)
    return {k:('' if v is None else str(v)) for k,v in row.items()}

def get_session(user):
    obj, _ = CSVSession.objects.get_or_create(user=user)
    return obj

# ── Auth ──────────────────────────────────────────────────────────────────────
class LoginView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response({'error':'Invalid credentials'}, status=401)
        if not user.check_password(password):
            return Response({'error':'Invalid credentials'}, status=401)
        refresh = RefreshToken.for_user(user)
        return Response({'access':str(refresh.access_token),'refresh':str(refresh),'user':UserSerializer(user).data})

class LogoutView(APIView):
    def post(self, request):
        try:
            RefreshToken(request.data.get('refresh')).blacklist()
        except: pass
        return Response({'message':'Logged out'})

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    def perform_create(self, serializer):
        if serializer.validated_data.get('role') == 'admin':
            if not self.request.user.is_authenticated or self.request.user.role != 'admin':
                from rest_framework.exceptions import PermissionDenied
                raise PermissionDenied("Only admins can create admin accounts.")
        serializer.save()

# ── Profile ───────────────────────────────────────────────────────────────────
class ProfileView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)
    def patch(self, request):
        if 'role' in request.data and request.user.role != 'admin':
            return Response({'error':'Cannot change role'}, status=403)
        s = UserSerializer(request.user, data=request.data, partial=True)
        if s.is_valid():
            s.save(); return Response(s.data)
        return Response(s.errors, status=400)

class ChangePasswordView(APIView):
    def post(self, request):
        s = ChangePasswordSerializer(data=request.data)
        if not s.is_valid(): return Response(s.errors, status=400)
        if not request.user.check_password(s.validated_data['old_password']):
            return Response({'error':'Old password incorrect'}, status=400)
        request.user.set_password(s.validated_data['new_password'])
        request.user.save()
        return Response({'message':'Password updated'})

# ── Upload ────────────────────────────────────────────────────────────────────
ACCEPTED = {'.csv','.xlsx','.xls','.ods'}

class UploadCSVView(APIView):
    def post(self, request):
        t0 = time.time()
        file = request.FILES.get('file')
        if not file: return Response({'error':'No file provided'}, status=400)
        ext = '.' + file.name.rsplit('.',1)[-1].lower() if '.' in file.name else ''
        if ext not in ACCEPTED: return Response({'error':'Unsupported file type'}, status=400)
        try:
            df = _read_file(file)
        except Exception as e:
            return Response({'error':f'Parse failed: {e}'}, status=400)
        raw_path = _session_path(request.user.id, 'raw')
        _save_df(df, raw_path)
        report = validate_csv(df)
        sess = get_session(request.user)
        sess.raw_data = raw_path; sess.corrected_data = ''; sess.save()
        return Response({
            'columns':list(df.columns), 'row_count':len(df),
            'preview':_preview(df), 'report':report,
            'processing_time':f"{round(time.time()-t0,2)}s",
        })

# ── Auto Correct ──────────────────────────────────────────────────────────────
class AutoCorrectView(APIView):
    def post(self, request):
        t0 = time.time()
        sess = get_session(request.user)
        if not sess.raw_data or not os.path.exists(sess.raw_data):
            return Response({'error':'Upload a file first'}, status=400)
        df = _load_df(sess.raw_data)
        corrected_df, corrections = auto_correct_csv(df)
        corrected_path = _session_path(request.user.id, 'corrected')
        _save_df(corrected_df, corrected_path)
        sess.corrected_data = corrected_path; sess.save()

        null_counts = {col:int(corrected_df[col].is_null().sum()) for col in corrected_df.columns if corrected_df[col].is_null().any()}
        null_rows = []
        for col in corrected_df.columns:
            for idx in corrected_df[col].is_null().arg_true().to_list()[:100]:
                null_rows.append({'row_index':int(idx),'column':col})
            if len(null_rows)>=100: break

        return Response({
            'corrected_preview':_preview(corrected_df),
            'null_rows':null_rows, 'null_counts':null_counts,
            'total_null_rows':sum(null_counts.values()),
            'total_rows':len(corrected_df),
            'corrections':corrections,
            'processing_time':f"{round(time.time()-t0,2)}s",
        })

# ── Fill Null ─────────────────────────────────────────────────────────────────
class FillNullView(APIView):
    def post(self, request):
        sess = get_session(request.user)
        data_path = sess.corrected_data or sess.raw_data
        if not data_path or not os.path.exists(data_path):
            return Response({'error':'No data found'}, status=400)
        row_index = request.data.get('row_index')
        column = request.data.get('column')
        value = request.data.get('value')
        if row_index is None or not column:
            return Response({'error':'row_index and column required'}, status=400)
        df = _load_df(data_path)
        if column not in df.columns:
            return Response({'error':f'Column "{column}" not found'}, status=400)
        df = df.with_columns(
            pl.when(pl.int_range(pl.len()).eq(int(row_index)))
            .then(pl.lit(value)).otherwise(pl.col(column)).alias(column)
        )
        corrected_path = _session_path(request.user.id, 'corrected')
        _save_df(df, corrected_path)
        sess.corrected_data = corrected_path; sess.save()
        return Response({'message':'Value updated','updated_row':_row_dict(df,int(row_index)),'updated_preview':_preview(df)})

# ── Download ──────────────────────────────────────────────────────────────────
class DownloadCSVView(APIView):
    def post(self, request):
        sess = get_session(request.user)
        data_path = sess.corrected_data or sess.raw_data
        if not data_path or not os.path.exists(data_path):
            return Response({'error':'No data available'}, status=400)
        fmt = request.data.get('format','csv').lower()
        if fmt == 'xlsx':
            df = _load_df(data_path)
            buf = io.BytesIO()
            df.fill_null('').to_pandas().to_excel(buf, index=False, engine='openpyxl')
            buf.seek(0)
            resp = HttpResponse(buf.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            resp['Content-Disposition'] = 'attachment; filename="corrected_data.xlsx"'
        else:
            resp = HttpResponse(open(data_path,'rb'), content_type='text/csv')
            resp['Content-Disposition'] = 'attachment; filename="corrected_data.csv"'
        resp['Access-Control-Expose-Headers'] = 'Content-Disposition'
        return resp

# ── Feedback ──────────────────────────────────────────────────────────────────
class FeedbackView(APIView):
    def post(self, request):
        s = FeedbackSerializer(data=request.data)
        if s.is_valid():
            s.save(user=request.user); return Response(s.data, status=201)
        return Response(s.errors, status=400)

# ── Admin ─────────────────────────────────────────────────────────────────────
class AdminUserListView(APIView):
    def get(self, request):
        if request.user.role != 'admin': return Response({'error':'Forbidden'}, status=403)
        users = User.objects.filter(role='user').values('id','username','email','first_name','last_name')
        return Response(list(users))

class AdminUserDeleteView(APIView):
    def delete(self, request, pk):
        if request.user.role != 'admin': return Response({'error':'Forbidden'}, status=403)
        try:
            User.objects.get(pk=pk, role='user').delete()
            return Response({'message':'User deleted'})
        except User.DoesNotExist:
            return Response({'error':'User not found'}, status=404)

class AdminFeedbackListView(APIView):
    def get(self, request):
        if request.user.role != 'admin': return Response({'error':'Forbidden'}, status=403)
        feedbacks = Feedback.objects.select_related('user').order_by('-created_at')
        return Response(FeedbackSerializer(feedbacks, many=True).data)

class AdminStatsView(APIView):
    def get(self, request):
        if request.user.role != 'admin': return Response({'error':'Forbidden'}, status=403)
        return Response({
            'total_users': User.objects.filter(role='user').count(),
            'total_feedbacks': Feedback.objects.count(),
            'avg_rating': Feedback.objects.aggregate(avg=__import__('django.db.models',fromlist=['Avg']).Avg('rating'))['avg'] or 0,
        })
