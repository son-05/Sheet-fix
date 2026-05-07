import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { Users, MessageSquare, BarChart2, Trash2, ArrowLeft, Shield } from 'lucide-react';
import api from '../utils/api';

export default function Admin() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useState('stats');
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [feedbacks, setFeedbacks] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (user?.role !== 'admin') { navigate('/dashboard'); return; }
    loadStats();
  }, [user]);

  const loadStats = async () => {
    setLoading(true);
    try {
      const [s, u, f] = await Promise.all([
        api.get('/admin/stats/'),
        api.get('/admin/users/'),
        api.get('/admin/feedbacks/'),
      ]);
      setStats(s.data); setUsers(u.data); setFeedbacks(f.data);
    } catch {} finally { setLoading(false); }
  };

  const deleteUser = async id => {
    if (!confirm('Delete this user?')) return;
    await api.delete(`/admin/users/${id}/delete/`);
    setUsers(us => us.filter(u => u.id !== id));
  };

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-logo"><Shield size={24}/><span>Admin</span></div>
        <nav className="sidebar-nav">
          {[{id:'stats',label:'Dashboard',icon:<BarChart2 size={18}/>},{id:'users',label:'Users',icon:<Users size={18}/>},{id:'feedbacks',label:'Feedbacks',icon:<MessageSquare size={18}/>}].map(i=>(
            <button key={i.id} className={`nav-item ${tab===i.id?'active':''}`} onClick={()=>setTab(i.id)}>{i.icon}{i.label}</button>
          ))}
          <button className="nav-item" onClick={()=>navigate('/dashboard')}><ArrowLeft size={18}/>Back to App</button>
        </nav>
        <div className="sidebar-user">
          <div className="user-avatar">{user?.username?.[0]?.toUpperCase()}</div>
          <div className="user-info"><span className="user-name">{user?.username}</span><span className="user-role">admin</span></div>
        </div>
      </aside>

      <main className="main-content">
        {loading && <div className="loading-overlay"><span className="spinner large"/></div>}

        {tab==='stats' && stats && (
          <div className="tab-content">
            <h2>Admin Dashboard</h2>
            <div className="summary-grid">
              <div className="summary-card" style={{'--accent':'#6366f1'}}>
                <span className="summary-val" style={{color:'#6366f1'}}>{stats.total_users}</span>
                <span className="summary-label">Total Users</span>
              </div>
              <div className="summary-card" style={{'--accent':'#22c55e'}}>
                <span className="summary-val" style={{color:'#22c55e'}}>{stats.total_feedbacks}</span>
                <span className="summary-label">Total Feedbacks</span>
              </div>
              <div className="summary-card" style={{'--accent':'#f59e0b'}}>
                <span className="summary-val" style={{color:'#f59e0b'}}>{Number(stats.avg_rating).toFixed(1)} ★</span>
                <span className="summary-label">Avg Rating</span>
              </div>
            </div>
          </div>
        )}

        {tab==='users' && (
          <div className="tab-content">
            <h2>Users ({users.length})</h2>
            <div className="table-wrap">
              <table className="issues-table">
                <thead><tr><th>ID</th><th>Username</th><th>Email</th><th>Name</th><th>Action</th></tr></thead>
                <tbody>
                  {users.length===0 ? <tr><td colSpan={5} className="no-data">No users found</td></tr>
                    : users.map(u=>(
                    <tr key={u.id}>
                      <td>{u.id}</td>
                      <td><b>{u.username}</b></td>
                      <td>{u.email}</td>
                      <td>{u.first_name} {u.last_name}</td>
                      <td><button className="btn-danger-sm" onClick={()=>deleteUser(u.id)}><Trash2 size={14}/> Delete</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab==='feedbacks' && (
          <div className="tab-content">
            <h2>Feedbacks ({feedbacks.length})</h2>
            <div className="feedback-grid">
              {feedbacks.length===0 ? <p className="no-data">No feedbacks yet</p>
                : feedbacks.map(f=>(
                <div key={f.id} className="feedback-card">
                  <div className="fb-header">
                    <div className="user-avatar sm">{f.username?.[0]?.toUpperCase()}</div>
                    <div><b>{f.username}</b><span className="fb-date">{new Date(f.created_at).toLocaleDateString()}</span></div>
                    <div className="fb-stars">{'★'.repeat(f.rating)}{'☆'.repeat(5-f.rating)}</div>
                  </div>
                  <p className="fb-msg">{f.message}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
