import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';
import { Send, Menu, FileText, UploadCloud, AlertCircle, CheckCircle2, LogOut, PlusCircle, ArrowLeft, Moon, Sun } from 'lucide-react';
import './App.css';

// Interceptors or defaults for token
axios.defaults.withCredentials = true;
const storedToken = localStorage.getItem('auth_token');
if (storedToken) {
  axios.defaults.headers.common['Authorization'] = `Bearer ${storedToken}`;
}

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const App = () => {
  // Global & Theme State
  const [theme, setTheme] = useState(localStorage.getItem('app_theme') || 'theme-light');
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isCheckingAuth, setIsCheckingAuth] = useState(true);

  // Navigation State
  const [showAuth, setShowAuth] = useState(false); // To toggle between Landing and Auth Forms
  const [isRegistering, setIsRegistering] = useState(false);

  // Auth Form State
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [authError, setAuthError] = useState(null);
  const [authSuccess, setAuthSuccess] = useState(null);

  // App State
  const [pdfList, setPdfList] = useState([]);
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [question, setQuestion] = useState('');
  const [conversation, setConversation] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [appError, setAppError] = useState(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

  const conversationEndRef = useRef(null);
  const fileInputRef = useRef(null);

  // ---------------- THEME LOGIC ----------------
  const toggleTheme = () => {
    const newTheme = theme === 'theme-light' ? 'theme-dark' : 'theme-light';
    setTheme(newTheme);
    localStorage.setItem('app_theme', newTheme);
  };

  // ---------------- AUTHENTICATION LOGIC ----------------
  useEffect(() => {
    const checkAuthStatus = async () => {
      try {
        await axios.get(`${API_URL}/me/`);
        setIsAuthenticated(true);
      } catch (err) {
        setIsAuthenticated(false);
      } finally {
        setIsCheckingAuth(false);
      }
    };
    checkAuthStatus();
  }, []);

  const handleAuth = async (e) => {
    e.preventDefault();
    setAuthError(null);
    setAuthSuccess(null);

    const endpoint = isRegistering ? '/register/' : '/login/';
    try {
      const res = await axios.post(`${API_URL}${endpoint}`, { email, password });

      if (isRegistering) {
        setAuthSuccess(res.data.message);
        setIsRegistering(false);
        setPassword('');
      } else {
        const token = res.data.access_token;
        if (token) {
          localStorage.setItem('auth_token', token);
          axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
        }
        setIsAuthenticated(true);
        setEmail('');
        setPassword('');
        setShowAuth(false);
      }
    } catch (err) {
      setAuthError(err.response?.data?.detail || "Authentication failed. Please check credentials.");
    }
  };

  const handleLogout = async () => {
    try {
      await axios.post(`${API_URL}/logout/`);
    } catch (err) {
      console.error(err);
    } finally {
      localStorage.removeItem('auth_token');
      delete axios.defaults.headers.common['Authorization'];
      localStorage.removeItem('last_selected_pdf');
      setIsAuthenticated(false);
      setShowAuth(false);
      setPdfList([]);
      setConversation([]);
      setSelectedDoc(null);
    }
  };

  // ---------------- DASHBOARD LOGIC ----------------
  useEffect(() => {
    if (isAuthenticated) {
      fetchPdfs();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  useEffect(() => {
    conversationEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [conversation]);

  const fetchPdfs = async () => {
    try {
      const res = await axios.get(`${API_URL}/get_uploaded_pdfs/`);
      const fetchedPdfs = res.data.pdfs || [];
      setPdfList(fetchedPdfs);

      const lastSelected = localStorage.getItem('last_selected_pdf');
      if (lastSelected && fetchedPdfs.some(d => d.pdf_id === lastSelected)) {
        handleDocumentChange(lastSelected);
      }
    } catch (err) {
      console.error("Could not fetch PDFs", err);
    }
  };

  const fetchConversationForPdf = async (pdfId) => {
    try {
      const res = await axios.get(`${API_URL}/get_conversation/?pdf_id=${pdfId}`);
      setConversation(res.data.conversation || []);
    } catch (err) {
      setAppError("Could not fetch conversation history.");
    }
  };

  const handleDocumentChange = (docId) => {
    setSelectedDoc(docId);
    localStorage.setItem('last_selected_pdf', docId);
    setAppError(null);
    fetchConversationForPdf(docId);
    if (window.innerWidth <= 768) setIsSidebarOpen(false);
  };

  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    setIsUploading(true);
    setAppError(null);

    try {
      const res = await axios.post(`${API_URL}/upload_pdf/`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      await fetchPdfs();
      if (res.data.pdf_id) {
        handleDocumentChange(res.data.pdf_id);
      }
    } catch (err) {
      setAppError(err.response?.data?.detail || "Failed to upload PDF.");
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleAskQuestion = async () => {
    if (!question.trim() || !selectedDoc) return;

    try {
      setIsLoading(true);
      setAppError(null);

      const newQuestion = question.trim();
      setQuestion('');

      setConversation(prev => [...prev, { question: newQuestion, answer: null }]);

      const token = localStorage.getItem('auth_token');
      const response = await axios.post(`${API_URL}/ask_question/`, {
        question: newQuestion,
        pdf_id: selectedDoc,
      }, {
        headers: { Authorization: `Bearer ${token}` }
      });

      setConversation(prev => {
        const updated = [...prev];
        updated[updated.length - 1].answer = response.data.answer;
        return updated;
      });

    } catch (error) {
      const serverError = error.response?.data?.detail || 'Failed to reach AI. Ensure your session is valid.';
      setAppError(serverError);
      setConversation(prev => prev.slice(0, -1));
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleAskQuestion();
    }
  };

  // ---------------- RENDER ----------------
  if (isCheckingAuth) {
    return <div className={`app-root ${theme}`} />
  }

  // --- UI: Auth Screens & Landing (Unauthenticated) ---
  if (!isAuthenticated) {
    return (
      <div className={`bg-surface text-on-surface selection:bg-primary-fixed selection:text-on-primary-fixed overflow-x-hidden min-h-screen ${theme}`}>

        {/* State 1: Enhanced Premium Front Page */}
        {!showAuth && (
          <>
            <nav className="fixed top-0 w-full z-50 bg-white/70 backdrop-blur-xl shadow-[0_20px_40px_rgba(27,27,29,0.04)]">
              <div className="max-w-7xl mx-auto flex justify-between items-center px-8 h-20">
                <div className="flex items-center gap-2">
                  <span className="material-symbols-outlined text-[#b41446] text-3xl">architecture</span>
                  <span className="text-2xl font-bold tracking-tighter text-[#1b1b1d]">DocAtelier</span>
                </div>
                <div className="flex items-center gap-6">
                  <button onClick={toggleTheme} className="p-3 rounded-full hover:bg-surface-container transition-colors text-on-surface">
                    {theme === 'theme-light' ? <Moon size={20} /> : <Sun size={20} />}
                  </button>
                  <button onClick={() => setShowAuth(true)} className="bg-primary text-on-primary px-6 py-2.5 rounded-full font-semibold tracking-tight active:scale-95 transition-transform shadow-md hover:shadow-lg">
                    Login
                  </button>
                </div>
              </div>
            </nav>

            <main className="mesh-bg pt-20">
              {/* Hero Section */}
              <section className="relative px-6 pt-16 pb-24 flex flex-col items-center text-center overflow-hidden">
                {/* Floating Elements */}
                <div className="absolute top-10 -left-10 w-40 h-40 bg-primary/10 rounded-full blur-3xl"></div>
                <div className="absolute bottom-20 -right-10 w-60 h-60 bg-primary-container/10 rounded-full blur-3xl"></div>

                {/* Glassmorphic Floating Code Snippet */}
                <div className="glass-card absolute top-24 right-4 md:right-10 p-4 rounded-xl border border-white/40 shadow-xl hidden md:block">
                  <div className="flex gap-1.5 mb-2">
                    <div className="w-2 h-2 rounded-full bg-[#ff5f56]"></div>
                    <div className="w-2 h-2 rounded-full bg-[#ffbd2e]"></div>
                    <div className="w-2 h-2 rounded-full bg-[#27c93f]"></div>
                  </div>
                  <code className="text-[10px] text-primary/80 font-mono">analyze(entity_set)</code>
                </div>

                <h1 className="text-6xl md:text-8xl font-extrabold tracking-tighter text-on-surface mb-6 leading-[0.9]">
                  DocAtelier
                </h1>
                <p className="text-secondary text-lg md:text-xl max-w-md mx-auto mb-10 leading-relaxed font-medium">
                  The Digital Atelier for Modern Intelligence. Crafting the future of semantic precision.
                </p>
                <div className="relative z-10 w-full flex justify-center">
                  <button onClick={() => setShowAuth(true)} className="bg-[#f34971] text-white px-10 py-5 rounded-full text-xl font-bold shadow-[0_15px_30px_rgba(243,73,113,0.3)] hover:shadow-[0_20px_40px_rgba(243,73,113,0.4)] active:scale-95 transition-all">
                    Get Started
                  </button>
                </div>

                {/* Main Hero Visual */}
                <div className="mt-16 relative w-full max-w-sm mx-auto">
                  <div className="glass-card p-6 rounded-[3rem] border border-white/50 shadow-2xl relative z-10 bg-white/40">
                    <img alt="Atelier Visual" className="w-full h-64 object-cover rounded-[2rem]" src="https://lh3.googleusercontent.com/aida-public/AB6AXuBSL3zGKY0vqXPbLjX9sNNHcaVLzsayt1EQOiRHY38J9ukFkbs3O6KVs5ysASh0mOFEX0LGdsZJwdvXOd4-fNAuNpGmZqg-M7Np5-ICQZc7zSVE8D2nse43qdoE4SA3EAbJr3p8Zd2n-fGJYJqXQEkQq3joYwxP3eXDvD-RlkNqoHV8l1eWpF_-3eeOyMvv3SpRd1lBziUpfTpuhOnhHvLUBMoOd1n3l121R8b532nOmTURlj4_vIa1Cd97Vn5Fq2JEPX2-xIQEjs5q" />
                    <div className="mt-6 space-y-3">
                      <div className="h-2 w-3/4 bg-primary-container/20 rounded-full"></div>
                      <div className="h-2 w-full bg-surface-container-high rounded-full"></div>
                      <div className="h-2 w-1/2 bg-surface-container-high rounded-full"></div>
                    </div>
                  </div>
                  {/* Node Background */}
                  <div className="absolute -top-10 -left-10 z-0">
                    <span className="material-symbols-outlined text-primary/20 text-9xl">hub</span>
                  </div>
                </div>
              </section>

              {/* Features Bento Grid */}
              <section className="px-6 py-24 bg-surface-container-low">
                <div className="max-w-7xl mx-auto">
                  <div className="mb-16">
                    <span className="text-primary font-bold tracking-[0.2em] text-xs uppercase mb-4 block">Intelligence Suite</span>
                    <h2 className="text-4xl font-extrabold tracking-tight text-on-surface">Precision by Design</h2>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
                    {/* Feature 1 */}
                    <div className="md:col-span-8 bg-surface-container-lowest p-8 rounded-[3rem] shadow-sm flex flex-col justify-between min-h-[320px]">
                      <div>
                        <div className="w-14 h-14 rounded-2xl bg-primary-fixed flex items-center justify-center mb-8">
                          <span className="material-symbols-outlined text-primary text-3xl">psychology</span>
                        </div>
                        <h3 className="text-2xl font-bold text-on-surface mb-3">Deep Semantic Analysis</h3>
                        <p className="text-secondary leading-relaxed max-w-md">Our neural engines decode complex relationship structures within your data with artisan-level attention to detail.</p>
                      </div>
                      <div className="flex -space-x-2 mt-8">
                        <div className="w-8 h-8 rounded-full border-2 border-surface bg-primary-container"></div>
                        <div className="w-8 h-8 rounded-full border-2 border-surface bg-secondary"></div>
                        <div className="w-8 h-8 rounded-full border-2 border-surface bg-primary"></div>
                      </div>
                    </div>

                    {/* Feature 2 */}
                    <div className="md:col-span-4 bg-primary text-on-primary p-8 rounded-[3rem] shadow-xl flex flex-col justify-between">
                      <div className="w-14 h-14 rounded-2xl bg-white/20 backdrop-blur-md flex items-center justify-center mb-8">
                        <span className="material-symbols-outlined text-white text-3xl">speed</span>
                      </div>
                      <div>
                        <h3 className="text-2xl font-bold mb-3">Hyper-Scale Processing</h3>
                        <p className="text-white/80 leading-relaxed text-sm">Industrial power, studio refinement. Process millions of nodes in seconds without losing the thread.</p>
                      </div>
                    </div>

                    {/* Feature 3 */}
                    <div className="md:col-span-4 glass-card border border-white/60 p-8 rounded-[3rem] shadow-lg flex flex-col items-center text-center">
                      <div className="w-20 h-20 rounded-full bg-surface-container-highest flex items-center justify-center mb-6 shadow-inner">
                        <span className="material-symbols-outlined text-primary text-4xl" style={{ fontVariationSettings: "'FILL' 1" }}>shield</span>
                      </div>
                      <h3 className="text-xl font-bold text-on-surface mb-2">Enterprise Security</h3>
                      <p className="text-secondary text-sm">Vault-grade encryption wrapped in an elegant interface.</p>
                    </div>

                    {/* Decorative Branding */}
                    <div className="md:col-span-8 bg-[#1b1b1d] p-8 rounded-[3rem] relative overflow-hidden flex items-center justify-center min-h-[250px]">
                      <div className="absolute inset-0 opacity-20">
                        <img alt="Decorative Pattern" className="w-full h-full object-cover" src="https://lh3.googleusercontent.com/aida-public/AB6AXuAgWFOPpmfrpgG0835XZyYwCzdeqwZX6O2sJxV0U3USsBfN3BCGwnIq4pFEWP81cjJayKKULonRTZ2t-nxqlnYxjqjujkEA_VsvU2sa8M479Y3ryKXGC9O1tkLZ4cXiMA9nCtJM2KJ7PtCgb6VJnmWqtdyucP4pqnyjtoTweGNsd1dHjmk2N2nLXuz9V5Kghcw7X5Jv46_BDKyJMkBQmKE1Yb00c0tP2dfSrfFeQaz8xKK2pTxVf_L5wpB-c2ygnsc4U7T-NjgwqQmS" />
                      </div>
                      <div className="relative z-10 text-center">
                        <span className="text-white/40 text-sm tracking-[0.5em] uppercase font-bold">The Atelier Philosophy</span>
                        <div className="h-px w-12 bg-primary mx-auto my-6"></div>
                        <p className="text-white text-lg font-light italic">"Where intelligence meets elegance."</p>
                      </div>
                    </div>
                  </div>
                </div>
              </section>

              {/* Footer */}
              <footer className="bg-[#f6f3f5] w-full py-16">
                <div className="max-w-7xl mx-auto px-8">
                  <div className="pt-8 border-t border-surface-container-highest flex flex-col md:flex-row justify-between items-center gap-4">
                    <p className="font-label uppercase tracking-widest text-[10px] text-[#5f5e60]">
                      © 2024 DocAtelier. Crafted for the digital artisan.
                    </p>
                  </div>
                </div>
              </footer>
            </main>
          </>
        )}

        {/* State 2: Auth Card Overlay (Using the Rose palette) */}
        {showAuth && (
          <div className="fixed inset-0 z-50 w-full h-full flex justify-center items-center bg-background/80 glass-card transition-all">
            <div className="absolute top-6 left-6 right-6 flex justify-between items-center z-50">
              <button onClick={() => setShowAuth(false)} className="px-5 py-2.5 bg-surface-container-highest hover:bg-surface-variant border border-outline-variant/30 rounded-full text-on-surface flex items-center gap-2 transition-all hover:-translate-x-1">
                <ArrowLeft size={16} /> Back
              </button>
            </div>

            <div className="bg-surface backdrop-blur-3xl p-10 md:p-14 border border-outline-variant/20 w-full max-w-md rounded-[3rem] shadow-[0_20px_60px_-15px_rgba(180,20,70,0.15)] animate-[slideUpAndFade_0.4s_ease-out]">
              <h2 className="text-3xl font-bold mb-8 text-on-surface text-center font-headline">{isRegistering ? 'Create Account' : 'Welcome Back'}</h2>
              {authError && <div className="bg-error-container text-on-error-container border border-error/30 p-4 rounded-xl mb-6 text-sm text-center">{authError}</div>}
              {authSuccess && <div className="bg-green-50 text-green-800 border border-green-200 p-4 rounded-xl mb-6 text-sm text-center">{authSuccess}</div>}

              <form onSubmit={handleAuth} className="space-y-5">
                <div>
                  <label className="block text-on-surface-variant text-sm font-medium mb-2 pl-1">Email Address</label>
                  <input
                    type="email"
                    required
                    className="w-full px-5 py-4 bg-surface-container-highest border border-outline-variant/50 rounded-xl text-on-surface placeholder-outline focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-all"
                    value={email}
                    onChange={e => setEmail(e.target.value)}
                    placeholder="you@email.com"
                  />
                </div>
                <div>
                  <label className="block text-on-surface-variant text-sm font-medium mb-2 pl-1">Password</label>
                  <input
                    type="password"
                    required
                    className="w-full px-5 py-4 bg-surface-container-highest border border-outline-variant/50 rounded-xl text-on-surface placeholder-outline focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-all"
                    value={password}
                    onChange={e => setPassword(e.target.value)}
                    placeholder="••••••••••"
                  />
                </div>
                <button type="submit" className="w-full mt-4 py-4 bg-[#f34971] hover:bg-[#d7335d] active:scale-[0.98] text-white rounded-xl font-bold transition-all shadow-[0_10px_20px_rgba(243,73,113,0.3)]">
                  {isRegistering ? 'Register' : 'Login'}
                </button>
              </form>
              <div className="text-center mt-8 text-outline text-sm">
                {isRegistering ? 'Already have an account? ' : 'First time here? '}
                <span className="text-[#f34971] hover:text-[#d7335d] cursor-pointer font-bold underline underline-offset-4" onClick={() => { setIsRegistering(!isRegistering); setAuthError(null); setAuthSuccess(null); }}>
                  {isRegistering ? 'Sign In' : 'Create an account'}
                </span>
              </div>
            </div>
          </div>
        )}
      </div>
    );
  }


  // --- UI: Main App Dashboard (Authenticated) ---
  return (
    <div className={`app-root dashboard-root ${theme} bg-surface text-on-surface`}>
      {/* Sidebar Area */}
      <aside className={`sidebar ${isSidebarOpen ? 'open' : ''} bg-surface-container-low border-r border-outline-variant/20 shadow-xl`}>
        <div className="sidebar-header p-6 border-b border-outline-variant/10">
          <div className="brand flex items-center gap-3">
            <span className="material-symbols-outlined text-primary text-3xl">architecture</span>
            <span className="text-xl font-black tracking-tighter text-on-surface">DocAtelier</span>
          </div>
        </div>

        <div className="pdf-list p-4 flex-1 overflow-y-auto">
          <div className="pdf-list-title flex justify-between items-center mb-6 px-2">
            <span className="text-[10px] font-bold tracking-[0.2em] uppercase text-primary">Your Collection</span>
            <button 
               onClick={() => { setSelectedDoc(null); localStorage.removeItem('last_selected_pdf'); setAppError(null); }}
               className="text-primary hover:text-primary-container transition-colors flex items-center gap-1.5 text-xs font-bold"
               title="Upload new document">
               <PlusCircle size={14} /> New
            </button>
          </div>
          {pdfList.length === 0 ? (
            <div className="text-secondary text-sm px-2 italic">Empty atelier...</div>
          ) : (
            <div className="space-y-1.5">
              {pdfList.map((doc) => (
                <div
                  key={doc.pdf_id}
                  className={`group flex items-center gap-3 p-3.5 rounded-2xl cursor-pointer transition-all ${
                    doc.pdf_id === selectedDoc 
                    ? 'bg-primary text-on-primary shadow-lg shadow-primary/20 scale-[1.02]' 
                    : 'hover:bg-surface-container text-on-surface-variant'
                  }`}
                  onClick={() => handleDocumentChange(doc.pdf_id)}
                >
                  <FileText className={doc.pdf_id === selectedDoc ? 'text-on-primary' : 'text-primary/60'} size={18} />
                  <span className="text-sm font-semibold truncate flex-1">{doc.filename}</span>
                  {doc.pdf_id === selectedDoc && <CheckCircle2 size={14} className="text-on-primary" />}
                </div>
              ))}
            </div>
          )}
        </div>
        
        <div className="p-4 border-t border-outline-variant/10">
          <button 
            className="w-full flex items-center justify-center gap-2.5 p-3.5 rounded-2xl bg-surface-container-highest text-on-surface hover:bg-error/10 hover:text-error transition-all font-bold text-sm" 
            onClick={handleLogout}
          >
            <LogOut size={16} /> Logout
          </button>
        </div>
      </aside>

      {/* Main Experience */}
      <main className="main-content flex-1 flex flex-col mesh-bg relative overflow-hidden">
        <header className="header flex justify-between items-center px-8 h-20 bg-white/40 backdrop-blur-xl border-b border-outline-variant/10 z-20">
          <div className="flex items-center gap-4">
            <button className="md:hidden text-on-surface" onClick={() => setIsSidebarOpen(!isSidebarOpen)}>
              <Menu size={24} />
            </button>
            <div>
              <h1 className="text-lg font-black text-on-surface leading-none">Studio Workspace</h1>
              <p className="text-[10px] uppercase tracking-widest text-primary font-bold mt-1">Semantic Precision active</p>
            </div>
          </div>
          <button onClick={toggleTheme} className="p-2.5 rounded-full bg-surface-container text-on-surface hover:scale-110 transition-all shadow-sm">
             {theme === 'theme-light' ? <Moon size={18} /> : <Sun size={18} />}
          </button>
        </header>

        <div className="flex-1 overflow-hidden relative flex flex-col">
          {!selectedDoc ? (
            <div className="flex-1 flex flex-col items-center justify-center p-12 text-center">
              <input 
                type="file" 
                accept=".pdf" 
                className="hidden" 
                ref={fileInputRef}
                onChange={handleFileUpload}
              />
              <div 
                className={`w-full max-w-xl p-16 rounded-[3rem] border-4 border-dashed transition-all cursor-pointer flex flex-col items-center gap-6 ${
                  isUploading 
                  ? 'border-primary bg-primary/5 animate-pulse cursor-wait' 
                  : 'border-outline-variant/20 hover:border-primary/40 hover:bg-surface-container-low shadow-2xl hover:shadow-primary/5'
                }`}
                onClick={() => fileInputRef.current?.click()}
              >
                <div className="w-24 h-24 rounded-full bg-primary/10 flex items-center justify-center text-primary mb-2">
                  <UploadCloud size={48} />
                </div>
                <div>
                  <h3 className="text-2xl font-black text-on-surface mb-2">
                    {isUploading ? "Curating Intelligence..." : "Bring your Document to the Atelier"}
                  </h3>
                  <p className="text-secondary font-medium">
                    {isUploading ? "Whispering to the neural networks..." : "Upload a PDF to begin semantic analysis"}
                  </p>
                </div>
              </div>
              {appError && (
                <div className="mt-8 flex items-center gap-2 px-6 py-3 rounded-full bg-error-container text-on-error-container border border-error/20 font-bold text-sm animate-bounce">
                  <AlertCircle size={18} /> {appError}
                </div>
              )}
            </div>
          ) : (
            <>
              <div className="flex-1 overflow-y-auto p-6 md:p-12 space-y-8 h-full scroll-smooth">
                {conversation.length === 0 && (
                  <div className="flex flex-col items-center justify-center h-full text-center text-secondary py-20">
                    <span className="material-symbols-outlined text-primary/20 text-7xl mb-6">docs_apps_script</span>
                    <p className="font-bold text-xl text-on-surface-variant">Your document is ready for questioning.</p>
                    <p className="text-sm mt-2">What secrets shall we uncover today?</p>
                  </div>
                )}
                
                {conversation.map((entry, index) => (
                  <div key={index} className="space-y-6">
                    {/* User Message */}
                    <div className="flex justify-end animate-[slideUpAndFade_0.3s_ease-out]">
                      <div className="max-w-[80%] bg-[#f34971] text-white p-5 rounded-[2rem] rounded-tr-sm shadow-xl shadow-primary/10 font-medium leading-relaxed">
                        {entry.question}
                      </div>
                    </div>

                    {/* AI Message */}
                    <div className="flex justify-start animate-[slideUpAndFade_0.4s_ease-out]">
                      <div className="max-w-[85%] bg-white/70 backdrop-blur-md p-6 rounded-[2.5rem] rounded-tl-sm border border-white/50 shadow-lg text-on-surface">
                        {entry.answer !== null ? (
                          <div className="prose prose-on-surface prose-p:leading-relaxed prose-strong:text-primary max-w-none">
                            <ReactMarkdown>{entry.answer}</ReactMarkdown>
                          </div>
                        ) : (
                          <div className="flex gap-2 p-4">
                            <div className="w-2 h-2 rounded-full bg-primary animate-bounce"></div>
                            <div className="w-2 h-2 rounded-full bg-primary animate-bounce [animation-delay:-0.15s]"></div>
                            <div className="w-2 h-2 rounded-full bg-primary animate-bounce [animation-delay:-0.3s]"></div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
                <div ref={conversationEndRef} className="h-4" />
              </div>

              {/* Chat Input Floating Container */}
              <div className="p-6 md:p-10 bg-gradient-to-t from-surface via-surface/80 to-transparent">
                <div className="max-w-4xl mx-auto flex items-end gap-3 glass-card p-4 rounded-[2.5rem] border border-white/40 shadow-2xl focus-within:shadow-primary/5 transition-all">
                  <textarea
                    className="flex-1 bg-transparent border-none focus:ring-0 p-3 text-on-surface placeholder-secondary font-medium resize-none max-h-40"
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    onKeyDown={handleKeyPress}
                    placeholder="Ask your atelier..."
                    disabled={isLoading}
                    rows={1}
                  />
                  <button
                    className="w-14 h-14 rounded-full bg-[#f34971] text-white flex items-center justify-center shadow-lg hover:shadow-primary/30 hover:scale-105 active:scale-95 transition-all disabled:opacity-50 disabled:grayscale"
                    onClick={handleAskQuestion}
                    disabled={isLoading || !question.trim()}
                  >
                    <Send size={24} />
                  </button>
                </div>
                {appError && (
                  <p className="text-center text-error text-[10px] font-bold uppercase tracking-widest mt-4 animate-pulse">
                    {appError}
                  </p>
                )}
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  );
};

export default App;
