import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { FileSpreadsheet, AlertCircle, CheckCircle } from 'lucide-react';
import api from '../utils/api';

export default function Register() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ username:'', email:'', password:'', first_name:'', last_name:'' });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const set = (k, v) => setForm(f => ({...f, [k]:v}));

  const handleSubmit = async e => {
    e.preventDefault(); setError(''); setLoading(true);
    try {
      await api.post('/auth/register/', form);
      navigate('/login');
    } catch(err) {
      const d = err.response?.data;
      setError(typeof d === 'object' ? Object.values(d).flat().join(' ') : 'Registration failed');
    } finally { setLoading(false); }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-logo"><FileSpreadsheet size={36}/><span>SheetFix</span></div>
        <h1 className="auth-title">Create account</h1>
        <p className="auth-sub">Start fixing your spreadsheets</p>

        {error && <div className="error-banner"><AlertCircle size={16}/> {error}</div>}

        <form onSubmit={handleSubmit} className="auth-form">
          <div className="field-row">
            <div className="field">
              <label>First Name</label>
              <input value={form.first_name} onChange={e=>set('first_name',e.target.value)} placeholder="First name"/>
            </div>
            <div className="field">
              <label>Last Name</label>
              <input value={form.last_name} onChange={e=>set('last_name',e.target.value)} placeholder="Last name"/>
            </div>
          </div>
          <div className="field">
            <label>Username *</label>
            <input value={form.username} onChange={e=>set('username',e.target.value)} placeholder="Choose a username" required/>
          </div>
          <div className="field">
            <label>Email *</label>
            <input type="email" value={form.email} onChange={e=>set('email',e.target.value)} placeholder="your@email.com" required/>
          </div>
          <div className="field">
            <label>Password *</label>
            <input type="password" value={form.password} onChange={e=>set('password',e.target.value)} placeholder="Min 6 characters" required/>
          </div>
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? <span className="spinner"/> : 'Create Account'}
          </button>
        </form>
        <p className="auth-link">Already have an account? <Link to="/login">Sign in</Link></p>
      </div>
    </div>
  );
}
