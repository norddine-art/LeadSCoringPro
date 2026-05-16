const API_BASE = window.location.protocol === 'file:' ? 'http://127.0.0.1:5051/api' : '/api';

// ── State Management ─────────────────────────────────────────────────────────
let state = {
    token: localStorage.getItem('lsp_token'),
    user: null,
    leads: [],
    stats: null,
    currentSection: 'home',
    onboarding: null // Profil client v2
};

// ── Icons ───────────────────────────────────────────────────────────────────
const ICONS = {
    check: `<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path></svg>`,
    error: `<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>`,
    loading: `<svg class="animate-spin h-5 w-5" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>`
};

// ── Initialisation ──────────────────────────────────────────────────────────
async function init() {
    updateNav();
    if (state.token) {
        const ok = await fetchUser();
        if (ok) {
            // Si on est sur home/login/register, go dashboard
            if (['home','login','register'].includes(state.currentSection)) {
                showSection('dashboard');
            } else {
                showSection(state.currentSection);
            }
        } else {
            showSection('home');
        }
    } else {
        showSection('home');
    }
}

// ── Navigation ──────────────────────────────────────────────────────────────
window.showSection = function(id) {
    state.currentSection = id;
    
    // Gardes de sécurité & Redirections Auth
    if (state.token && ['home', 'login', 'register'].includes(id)) {
        return showSection('dashboard');
    }
    
    const privateRoutes = ['dashboard', 'analytics', 'settings', 'profile'];
    if (privateRoutes.includes(id) && !state.token) {
        return showSection('login');
    }

    renderSection(id);
    updateNav();

    // Trigger data loading
    if (id === 'dashboard') fetchDashboardData();
    if (id === 'analytics') loadAnalytics();
    if (id === 'settings')  loadSettings();
    if (id === 'profile')   loadProfile();
    if (id === 'pricing')   renderPricing();
};

function updateNav() {
    const navAuth = document.getElementById('nav-auth');
    const navPrivate = document.getElementById('nav-private');

    if (state.token && state.user) {
        if (navPrivate) navPrivate.style.display = 'flex';
        navAuth.innerHTML = `
            <div class="flex items-center gap-3">
                <span class="text-[10px] font-black px-2 py-0.5 bg-accent-500 text-dark-950 rounded uppercase">${state.user.plan}</span>
                <div onclick="showSection('profile')" class="w-8 h-8 rounded-full bg-dark-800 border border-dark-700 flex items-center justify-center text-xs font-bold text-accent-400 cursor-pointer hover:border-accent-500 transition-all">
                    ${(state.user.first_name || state.user.email)[0].toUpperCase()}
                </div>
                <button onclick="logout()" class="text-neutral-500 hover:text-white transition-colors">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"></path></svg>
                </button>
            </div>
        `;
    } else {
        if (navPrivate) navPrivate.style.display = 'none';
        navAuth.innerHTML = `
            <button onclick="showSection('login')" class="text-neutral-400 hover:text-white font-medium">Login</button>
            <button onclick="showSection('register')" class="bg-accent-500 hover:bg-accent-600 text-dark-950 font-bold px-5 py-2 rounded-lg transition-all">Sign Up</button>
        `;
    }
}

function renderSection(id) {
    const app = document.getElementById('app');
    
    if (id === 'home') {
        app.innerHTML = `
            <div class="py-24 px-4 text-center max-w-5xl mx-auto">
                <div class="inline-flex items-center gap-2 px-3 py-1 bg-accent-500/10 border border-accent-500/20 rounded-full text-accent-400 text-xs font-bold mb-8">
                    <span class="w-2 h-2 bg-accent-500 rounded-full animate-pulse"></span>
                    SCALING OUTBOUND WITH AI
                </div>
                <h1 class="text-6xl md:text-8xl font-bold text-white mb-8 tracking-tighter leading-tight">
                    Turn loose data into <br><span class="bg-gradient-to-r from-accent-400 to-accent-400 bg-clip-text text-transparent">predictable revenue.</span>
                </h1>
                <p class="text-xl text-neutral-400 mb-12 max-w-2xl mx-auto leading-relaxed">
                    LeadScoringPro uses OSINT intelligence and LLMs to identify, score, and contact your best B2B leads automatically.
                </p>
                <div class="flex flex-col sm:flex-row gap-5 justify-center">
                    <button onclick="showSection('register')" class="bg-accent-500 hover:bg-accent-600 text-dark-950 font-bold px-10 py-5 rounded-2xl transition-all shadow-2xl shadow-accent-500/30 text-lg">
                        Start Identifying Leads
                    </button>
                    <button onclick="showSection('pricing')" class="bg-dark-900 border border-dark-800 hover:border-accent-500/50 text-white px-10 py-5 rounded-2xl transition-all text-lg">
                        View Pricing
                    </button>
                </div>
            </div>
        `;
    } 
    else if (id === 'pricing') {
        app.innerHTML = `
            <div class="py-24 px-4 max-w-7xl mx-auto">
                <div class="text-center mb-16">
                    <h2 class="text-4xl md:text-5xl font-bold text-white mb-4">Simple, transparent pricing</h2>
                    <p class="text-neutral-400">Choose the plan that fits your outreach needs.</p>
                </div>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-8" id="pricing-grid">
                    <div class="col-span-3 py-20 text-center text-neutral-500">${ICONS.loading} Loading plans...</div>
                </div>
            </div>
        `;
    }
    else if (id === 'login' || id === 'register') {
        const isLogin = id === 'login';
        app.innerHTML = `
            <div class="py-20 px-4">
                <div class="max-w-md mx-auto bg-dark-900/50 border border-dark-800 p-10 rounded-3xl backdrop-blur-xl">
                    <h2 class="text-3xl font-bold text-white mb-2">${isLogin ? 'Welcome Back' : 'Create Account'}</h2>
                    <p class="text-neutral-400 mb-8">${isLogin ? 'Enter your credentials' : 'Join the elite outreach engine'}</p>
                    <div class="space-y-4">
                        <input type="email" id="auth-email" placeholder="Email" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl outline-none focus:border-accent-500 text-white">
                        <input type="password" id="auth-password" placeholder="Password" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl outline-none focus:border-accent-500 text-white">
                        <button id="auth-btn" onclick="${isLogin ? 'handleLogin()' : 'handleRegister()'}" class="w-full bg-accent-500 h-14 text-dark-950 font-bold rounded-xl hover:bg-accent-400 transition-all">
                            ${isLogin ? 'Log In' : 'Create Account'}
                        </button>
                    </div>
                    <p class="mt-6 text-center text-neutral-500">
                        ${isLogin ? "Don't have an account?" : "Already have an account?"}
                        <a href="javascript:void(0)" onclick="showSection('${isLogin ? 'register' : 'login'}')" class="text-accent-500 font-bold">
                            ${isLogin ? 'Sign Up' : 'Log In'}
                        </a>
                    </p>
                </div>
            </div>
        `;
    }
    else if (id === 'dashboard') {
        app.innerHTML = `
            <div class="py-10 px-4 max-w-7xl mx-auto">
                <!-- Banner Onboarding v2 -->
                <div id="onboarding-banner" class="hidden mb-8 bg-gradient-to-r from-accent-500/20 to-accent-500/20 border border-accent-500/30 p-6 rounded-3xl flex flex-col md:flex-row items-center justify-between gap-4">
                    <div class="flex items-center gap-4">
                        <div class="w-12 h-12 bg-accent-500 rounded-2xl flex items-center justify-center text-dark-950">
                            <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"></path></svg>
                        </div>
                        <div>
                            <h3 class="font-bold text-white">Configurez votre Agent IA Régional</h3>
                            <p class="text-sm text-neutral-400">Définissez votre cible pour activer le scraping intelligent (Bayt, Maddyness, etc.)</p>
                        </div>
                    </div>
                    <button onclick="openOnboardingModal()" class="bg-accent-500 hover:bg-accent-400 text-dark-950 font-bold px-6 py-3 rounded-xl transition-all whitespace-nowrap">
                        Démarrer l'Onboarding
                    </button>
                </div>

                <div class="flex flex-col md:flex-row justify-between items-start md:items-center mb-10 gap-6">
                    <div>
                        <h1 class="text-4xl font-bold text-white mb-1">Command Center</h1>
                        <p class="text-neutral-500">Monitoring real-time business opportunities</p>
                    </div>
                    <div class="flex gap-3">
                        <button onclick="runAutopilotV2()" id="run-autopilot-btn" class="bg-accent-500 hover:bg-accent-400 text-dark-950 font-bold px-8 py-3 rounded-xl flex items-center gap-2 transition-all shadow-lg shadow-accent-500/20">
                            🚀 Autopilot IA (Régional)
                        </button>
                        <button onclick="batchSendApproved()" id="batch-send-btn" class="bg-dark-800 hover:bg-dark-700 text-white font-bold px-6 py-3 rounded-xl transition-all hidden">
                            📤 Envoyer les emails approuvés
                        </button>
                    </div>
                </div>

                <div class="grid grid-cols-1 md:grid-cols-4 gap-6 mb-10">
                    <div class="bg-dark-900/50 border border-dark-800 p-6 rounded-2xl">
                        <div class="text-neutral-500 text-[10px] font-black uppercase tracking-widest mb-1">Available Credits</div>
                        <div id="stat-credits" class="text-3xl font-bold text-white">--</div>
                    </div>
                    <div class="bg-dark-900/50 border border-dark-800 p-6 rounded-2xl">
                        <div class="text-neutral-500 text-[10px] font-black uppercase tracking-widest mb-1">Leads Identified</div>
                        <div id="stat-leads" class="text-3xl font-bold text-white">--</div>
                    </div>
                    <div class="bg-dark-900/50 border border-dark-800 p-6 rounded-2xl">
                        <div class="text-neutral-500 text-[10px] font-black uppercase tracking-widest mb-1">Avg Score</div>
                        <div id="stat-score" class="text-3xl font-bold text-accent-400">--</div>
                    </div>
                    <div class="bg-dark-900/50 border border-dark-800 p-6 rounded-2xl">
                        <div class="text-neutral-500 text-[10px] font-black uppercase tracking-widest mb-1">Response Rate</div>
                        <div id="stat-replies" class="text-3xl font-bold text-white">0%</div>
                    </div>
                </div>

                <div class="bg-dark-900/50 border border-dark-800 rounded-3xl overflow-hidden">
                    <div class="p-6 border-b border-dark-800 flex justify-between items-center bg-dark-900/30">
                        <h3 class="font-bold text-white">Verified High-Potential Leads</h3>
                        <div class="flex gap-4 items-center">
                            <span class="text-xs text-neutral-500" id="leads-count-v2">-- leads</span>
                            <button onclick="fetchLeads()" class="text-xs font-bold text-accent-500 hover:text-accent-400">REFRESH SYNC</button>
                        </div>
                    </div>
                    <div class="overflow-x-auto">
                        <table class="w-full text-left">
                            <thead class="bg-dark-950/50 text-neutral-500 text-[10px] font-black uppercase tracking-widest">
                                <tr>
                                    <th class="p-6">Lead / Company</th>
                                    <th class="p-6">Region / Industry</th>
                                    <th class="p-6">AI Evaluation</th>
                                    <th class="p-6">Status</th>
                                    <th class="p-6 text-right">Action</th>
                                </tr>
                            </thead>
                            <tbody id="leads-table" class="divide-y divide-dark-800">
                                <tr><td colspan="5" class="p-20 text-center text-neutral-600">${ICONS.loading} Syncing leads...</td></tr>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        `;
        checkOnboarding();
    }
    else if (id === 'analytics') {
        app.innerHTML = `
            <div class="py-10 px-4 max-w-7xl mx-auto">
                <h1 class="text-4xl font-bold text-white mb-10">Real-Time Analytics</h1>
                
                <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-10">
                    <div class="bg-dark-900/50 border border-dark-800 p-8 rounded-3xl lg:col-span-2">
                        <h3 class="text-sm font-bold text-neutral-500 uppercase tracking-widest mb-6">Pipeline Velocity (Leads Scraped)</h3>
                        <div class="h-64"><canvas id="chart-daily"></canvas></div>
                    </div>
                    <div class="bg-dark-900/50 border border-dark-800 p-8 rounded-3xl">
                        <h3 class="text-sm font-bold text-neutral-500 uppercase tracking-widest mb-6">Lead Quality (Score Distribution)</h3>
                        <div class="h-64 flex items-center justify-center">
                             <canvas id="chart-quality" width="200" height="200"></canvas>
                        </div>
                    </div>
                </div>

                <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div class="bg-dark-900/50 border border-dark-800 p-8 rounded-3xl">
                        <h3 class="text-sm font-bold text-neutral-500 uppercase tracking-widest mb-6">Source Performance</h3>
                        <div class="h-48"><canvas id="chart-sources"></canvas></div>
                    </div>
                    <div class="bg-dark-900/50 border border-dark-800 p-8 rounded-3xl">
                        <h3 class="text-sm font-bold text-neutral-500 uppercase tracking-widest mb-6">Top Industries Found</h3>
                        <div id="list-industries" class="space-y-4">
                            <!-- Dynamic -->
                        </div>
                    </div>
                </div>
            </div>
        `;
    }
    else if (id === 'settings') {
        app.innerHTML = `
            <div class="py-10 px-4 max-w-3xl mx-auto">
                <h1 class="text-4xl font-bold text-white mb-10">System Settings</h1>
                
                <div class="bg-dark-900/50 border border-dark-800 rounded-3xl overflow-hidden mb-8">
                    <div class="p-6 border-b border-dark-800 bg-dark-900/30">
                        <h3 class="font-bold text-white flex items-center gap-2">
                            <svg class="w-5 h-5 text-accent-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"></path></svg>
                            Outbound SMTP Configuration
                        </h3>
                        <p class="text-[10px] text-neutral-500 mt-1 uppercase font-bold tracking-wider">Configurez votre serveur email pour envoyer des messages IA automatiquement.</p>
                    </div>
                    <div class="p-8 space-y-6">
                        <div class="grid grid-cols-2 gap-4">
                            <div>
                                <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">SMTP Host</label>
                                <input id="smtp-host" type="text" placeholder="smtp.gmail.com" class="w-full bg-dark-950 border border-dark-800 p-3 rounded-xl text-white outline-none focus:border-accent-500">
                            </div>
                            <div>
                                <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">SMTP Port</label>
                                <input id="smtp-port" type="number" placeholder="587" class="w-full bg-dark-950 border border-dark-800 p-3 rounded-xl text-white outline-none focus:border-accent-500">
                            </div>
                        </div>
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">SMTP User / Email</label>
                            <input id="smtp-user" type="email" placeholder="you@gmail.com" class="w-full bg-dark-950 border border-dark-800 p-3 rounded-xl text-white outline-none focus:border-accent-500">
                        </div>
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">SMTP Password (or App Password)</label>
                            <input id="smtp-pass" type="password" placeholder="••••••••" class="w-full bg-dark-950 border border-dark-800 p-3 rounded-xl text-white outline-none focus:border-accent-500">
                        </div>
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Display Name (From)</label>
                            <input id="smtp-name" type="text" placeholder="John Doe — SaaS Outreach" class="w-full bg-dark-950 border border-dark-800 p-3 rounded-xl text-white outline-none focus:border-accent-500">
                        </div>
                        
                        <div class="flex gap-4 pt-4">
                            <button onclick="saveEmailConfig()" id="btn-save-smtp" class="bg-accent-500 text-dark-950 font-bold px-6 py-3 rounded-xl hover:bg-accent-400 transition-all">Save Config</button>
                            <button onclick="testEmailConfig()" id="btn-test-smtp" class="bg-dark-800 text-white font-bold px-6 py-3 rounded-xl hover:bg-dark-700 transition-all">Test Connection</button>
                        </div>
                    </div>
                </div>

                <div class="bg-dark-900/50 border border-dark-800 rounded-3xl overflow-hidden">
                    <div class="p-6 border-b border-dark-800 bg-dark-900/30">
                        <h3 class="font-bold text-white flex items-center gap-2">
                             🚀 Autopilot Strategy
                        </h3>
                        <p class="text-[10px] text-neutral-500 mt-1 uppercase font-bold tracking-wider">Définissez la profondeur de recherche de l'IA (Expert = plus précis).</p>
                    </div>
                    <div class="p-8 space-y-6">
                         <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Analysis Precision</label>
                            <select id="set-precision" class="w-full bg-dark-950 border border-dark-800 p-3 rounded-xl text-white outline-none focus:border-accent-500">
                                <option value="fast">Fast (Basic Analysis)</option>
                                <option value="smart" selected>Balanced (Context Aware)</option>
                                <option value="expert">Expert (Deep Research)</option>
                            </select>
                        </div>
                        <button onclick="saveSettings()" id="btn-save-settings" class="bg-dark-800 text-white font-bold px-6 py-3 rounded-xl hover:bg-dark-700 transition-all w-full">Apply Global Settings</button>
                    </div>
                </div>
            </div>
        `;
    }
    else if (id === 'profile') {
        app.innerHTML = `
            <div class="py-10 px-4 max-w-2xl mx-auto">
                <h1 class="text-4xl font-bold text-white mb-10">Your Profile</h1>
                <div class="bg-dark-900/50 border border-dark-800 p-10 rounded-3xl">
                    <div class="grid grid-cols-2 gap-6 mb-8">
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">First Name</label>
                            <input id="p-first-name" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none">
                        </div>
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Last Name</label>
                            <input id="p-last-name" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none">
                        </div>
                    </div>
                    <div class="mb-8">
                        <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Your Company</label>
                        <input id="p-company" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none">
                    </div>
                    <div class="mb-10">
                        <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Elevator Pitch (Help AI personalize emails)</label>
                        <textarea id="p-pitch" rows="4" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none resize-none"></textarea>
                    </div>
                    <button onclick="saveProfile()" id="btn-save-profile" class="w-full bg-accent-500 text-dark-950 font-bold py-4 rounded-2xl hover:bg-accent-400 transition-all">Update My Profile</button>
                </div>
            </div>
        `;
    }
}

// ── Authentication ──────────────────────────────────────────────────────────
async function fetchUser() {
    try {
        const r = await fetch(`${API_BASE}/auth/me`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        if (r.ok) {
            state.user = await r.json();
            updateNav();
            return true;
        }
    } catch(e) {}
    state.token = null;
    localStorage.removeItem('lsp_token');
    return false;
}

window.handleLogin = async function() {
    const email = document.getElementById('auth-email').value;
    const password = document.getElementById('auth-password').value;
    const btn = document.getElementById('auth-btn');
    
    btn.innerHTML = ICONS.loading;
    btn.disabled = true;

    try {
        const r = await fetch(`${API_BASE}/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        });
        const d = await r.json();
        if (r.ok) {
            state.token = d.access_token;
            localStorage.setItem('lsp_token', d.access_token);
            const ok = await fetchUser();
            if (ok) {
                showNotification('Welcome back!', 'check');
                showSection('dashboard');
            } else {
                showNotification('Session error', 'error');
            }
        } else {
            showNotification(d.detail || 'Login failed', 'error');
        }
    } catch(e) {
        showNotification('Connection error', 'error');
    } finally {
        btn.innerText = 'Login';
        btn.disabled = false;
    }
};

window.handleRegister = async function() {
    const email = document.getElementById('auth-email').value;
    const password = document.getElementById('auth-password').value;
    const btn = document.getElementById('auth-btn');

    if (password.length < 8) {
        showNotification('Password too short (8+ chars)', 'error');
        return;
    }

    btn.innerHTML = ICONS.loading;
    btn.disabled = true;

    try {
        const r = await fetch(`${API_BASE}/auth/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        });
        const d = await r.json();
        if (r.ok) {
            showNotification('Account created! Please login.', 'check');
            showSection('login');
        } else {
            showNotification(d.detail || 'Registration failed', 'error');
        }
    } catch(e) {
        showNotification('Connection error', 'error');
    } finally {
        btn.innerText = 'Sign Up';
        btn.disabled = false;
    }
};

window.logout = function() {
    state.token = null;
    state.user = null;
    localStorage.removeItem('lsp_token');
    updateNav();
    showSection('home');
    showNotification('Logged out', 'check');
};

// ── Data Fetching ───────────────────────────────────────────────────────────
async function fetchDashboardData() {
    try {
        const rStats = await fetch(`${API_BASE}/analytics/real`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        if (rStats.ok) {
            const d = await rStats.json();
            state.stats = d;
            document.getElementById('stat-credits').innerText = state.user.credits;
            document.getElementById('stat-leads').innerText   = d.totals.total_leads;
            document.getElementById('stat-score').innerText   = `${d.totals.avg_score}%`;
            document.getElementById('stat-replies').innerText = `${d.totals.reply_rate}%`;
        }
        fetchLeads();
    } catch(e) {}
}

async function fetchLeads() {
    const table = document.getElementById('leads-table');
    if (!table) return; // Protection si le DOM n'est pas prêt
    try {
        const r = await fetch(`${API_BASE}/leads`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        const d = await r.json();
        const leads = d.leads;
        state.leads = leads;
        
        const countEl = document.getElementById('leads-count-v2');
        if (countEl) countEl.innerText = `${d.total} leads total`;

        if (leads.length === 0) {
            table.innerHTML = `<tr><td colspan="5" class="p-20 text-center text-neutral-500">No leads yet. Configure your region and run Autopilot.</td></tr>`;
            return;
        }

        table.innerHTML = leads.map(l => {
            const statusColor = l.status === 'sent' ? 'text-accent-400' : l.status === 'approved' ? 'text-blue-400' : 'text-neutral-500';
            const scoreClass = l.score >= 70 ? 'text-accent-400' : l.score >= 40 ? 'text-yellow-400' : 'text-neutral-500';
            const aiBadge = l.ai_analyzed ? '<span class="ml-1 text-[9px] bg-accent-500/10 text-accent-400 border border-accent-500/20 px-1.5 py-0.5 rounded-full font-bold">AI</span>' : '';
            const reason = l.relevance_reason || l.message || 'AI Scored';
            const loc = l.location || '';
            const ind = l.industry || 'Tech';
            const intentColors = { high: 'bg-red-500/10 text-red-400 border-red-500/20', medium: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20', low: 'bg-neutral-800 text-neutral-500 border-dark-700' };
            const intentColor = intentColors[l.intent_level] || intentColors.low;
            const intentBadge = l.intent_level ? `<span class="text-[9px] px-1.5 py-0.5 rounded-full border font-bold ${intentColor}">${(l.intent_level || 'low').toUpperCase()}</span>` : '';
            const confColor = l.confidence === 'high' ? 'bg-green-400' : l.confidence === 'medium' ? 'bg-yellow-400' : 'bg-neutral-600';
            
            return `
            <tr class="hover:bg-dark-900/50 transition-colors group" title="${(l.score_explanation || '').replace(/"/g, '&quot;')}">
                <td class="p-6">
                    <div class="font-bold text-white flex items-center gap-2">${l.name}${aiBadge}</div>
                    <div class="text-[10px] text-neutral-500 mt-1 uppercase tracking-wider">${l.source}</div>
                    ${l.contact_email ? `<div class="text-[10px] text-accent-500/70 mt-0.5">📧 ${l.contact_email}</div>` : ''}
                </td>
                <td class="p-6">
                    <div class="text-sm text-slate-300 font-medium">${ind}</div>
                    <div class="text-[10px] text-neutral-500">${loc || 'Global'}</div>
                    <div class="text-[10px] text-neutral-600 capitalize">${l.lead_type || 'individual'}</div>
                </td>
                <td class="p-6">
                    <div class="flex items-center gap-2 mb-1">
                        <span class="w-1.5 h-1.5 rounded-full ${confColor}" title="Confidence: ${l.confidence || 'low'}"></span>
                        <span class="text-sm font-bold ${scoreClass}">${l.score}%</span>
                        ${intentBadge}
                        <span class="text-[10px] px-1.5 py-0.5 rounded ${l.score >= 70 ? 'bg-accent-500/10 text-accent-400' : l.score >= 40 ? 'bg-yellow-500/10 text-yellow-400' : 'bg-dark-800 text-neutral-500'}">${l.priority?.toUpperCase() || 'LOW'}</span>
                    </div>
                    <span class="text-[10px] text-neutral-500 italic line-clamp-2 max-w-[180px]">"${reason}"</span>
                </td>
                <td class="p-6">
                    <span class="text-xs ${statusColor} font-medium flex items-center gap-1">
                        <span class="w-1.5 h-1.5 rounded-full bg-current"></span>
                        ${(l.status || 'pending').toUpperCase()}
                    </span>
                </td>
                <td class="p-6 text-right">
                    <div class="flex justify-end gap-2">
                        <button onclick="openEmailPreview(${l.id})" class="bg-dark-800 hover:bg-accent-500/20 hover:text-accent-400 p-2.5 rounded-xl transition-all text-neutral-400 border border-dark-700" title="Review Email">
                           <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"></path></svg>
                        </button>
                        <button onclick="${l.status === 'sent' ? '' : 'sendLeadEmail('+l.id+')'}" class="${l.status === 'sent' ? 'bg-accent-500/10 text-accent-500 opacity-50 cursor-not-allowed' : 'bg-accent-500 hover:bg-accent-400 text-dark-950'} p-2.5 rounded-xl transition-all font-bold shadow-lg shadow-accent-500/20">
                            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"></path></svg>
                        </button>
                    </div>
                </td>
            </tr>
        `;}).join('');
    } catch(e) {
        console.error("fetchLeads error:", e);
        if (table) table.innerHTML = `<tr><td colspan="5" class="p-20 text-center text-red-500">Failed to load leads: ${e.message}</td></tr>`;
    }
}

// ── Analytics ───────────────────────────────────────────────────────────────
let charts = {};

async function loadAnalytics() {
    try {
        const r = await fetch(`${API_BASE}/analytics/real`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const d = await r.json();
        renderCharts(d);
        
        // List industries
        const indList = document.getElementById('list-industries');
        indList.innerHTML = d.by_industry.slice(0,5).map(i => `
            <div class="flex justify-between items-center">
                <span class="text-neutral-400">${i.industry}</span>
                <span class="font-bold text-white">${i.count}</span>
            </div>
        `).join('');
    } catch(e) {
        showNotification('Failed to load analytics', 'error');
    }
}

function renderCharts(data) {
    if (Object.keys(charts).length > 0) {
        Object.values(charts).forEach(c => c.destroy());
    }

    // 1. Daily Leads
    charts.daily = new Chart(document.getElementById('chart-daily'), {
        type: 'line',
        data: {
            labels: data.daily_leads.map(l => l.day),
            datasets: [{
                label: 'Leads Scraped',
                data: data.daily_leads.map(l => l.count),
                borderColor: '#10b981',
                backgroundColor: 'rgba(16, 185, 129, 0.1)',
                fill: true,
                tension: 0.4
            }]
        },
        options: {
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, grid: { color: '#1e293b' } }, x: { grid: { display: false } } }
        }
    });

    // 2. Score Donut
    charts.quality = new Chart(document.getElementById('chart-quality'), {
        type: 'doughnut',
        data: {
            labels: data.by_priority.map(p => p.priority.toUpperCase()),
            datasets: [{
                data: data.by_priority.map(p => p.count),
                backgroundColor: ['#10b981', '#fbbf24', '#ef4444'],
                borderWidth: 0
            }]
        },
        options: { cutout: '80%', plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8' } } } }
    });

    // 3. Source Distribution
    charts.sources = new Chart(document.getElementById('chart-sources'), {
        type: 'bar',
        data: {
            labels: data.by_source.map(s => s.source),
            datasets: [{
                label: 'Leads',
                data: data.by_source.map(s => s.count),
                backgroundColor: '#334155',
                borderRadius: 4
            }]
        },
        options: {
             plugins: { legend: { display: false } },
             scales: { y: { grid: { color: '#1e293b' } }, x: { grid: { display: false } } }
        }
    });
}

// ── Settings ────────────────────────────────────────────────────────────────
async function loadSettings() {
    try {
        const rSettings = await fetch(`${API_BASE}/settings`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const s = await rSettings.json();
        if (s.precision) document.getElementById('set-precision').value = s.precision;

        const rSmtp = await fetch(`${API_BASE}/email/config`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const c = await rSmtp.json();
        if (c.configured) {
            document.getElementById('smtp-host').value = c.smtp_host;
            document.getElementById('smtp-port').value = c.smtp_port;
            document.getElementById('smtp-user').value = c.smtp_user;
            document.getElementById('smtp-pass').value = '***';
            document.getElementById('smtp-name').value = c.from_name;
        }
    } catch(e) {}
}

window.saveSettings = async function() {
    const precision = document.getElementById('set-precision').value;
    try {
        const r = await fetch(`${API_BASE}/settings`, {
            method: 'POST',
            headers: { 
                'Authorization': `Bearer ${state.token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ precision })
        });
        if (r.ok) showNotification('Strategy saved', 'check');
    } catch(e) {}
};

window.saveEmailConfig = async function() {
    const config = {
        smtp_host: document.getElementById('smtp-host').value,
        smtp_port: document.getElementById('smtp-port').value,
        smtp_user: document.getElementById('smtp-user').value,
        smtp_password: document.getElementById('smtp-pass').value,
        from_name: document.getElementById('smtp-name').value
    };
    try {
        const r = await fetch(`${API_BASE}/email/config`, {
            method: 'POST',
            headers: { 
                'Authorization': `Bearer ${state.token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(config)
        });
        if (r.ok) showNotification('SMTP configured', 'check');
        else showNotification('Incomplete config', 'error');
    } catch(e) {}
};

window.testEmailConfig = async function() {
    const btn = document.getElementById('btn-test-smtp');
    btn.innerText = 'Testing...';
    try {
        const r = await fetch(`${API_BASE}/email/test`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const d = await r.json();
        if (r.ok) showNotification(d.message, 'check');
        else showNotification(d.detail, 'error');
    } catch(e) {
        showNotification('SMTP Error', 'error');
    } finally {
        btn.innerText = 'Test Connection';
    }
};

// ── Profile ─────────────────────────────────────────────────────────────────
async function loadProfile() {
    try {
        const r = await fetch(`${API_BASE}/profile`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const p = await r.json();
        document.getElementById('p-first-name').value= p.first_name || '';
        document.getElementById('p-last-name').value = p.last_name || '';
        document.getElementById('p-company').value   = p.company || '';
        document.getElementById('p-pitch').value     = p.description || '';
    } catch(e) {}
}

window.saveProfile = async function() {
    const data = {
        first_name:  document.getElementById('p-first-name').value,
        last_name:   document.getElementById('p-last-name').value,
        company:     document.getElementById('p-company').value,
        description: document.getElementById('p-pitch').value
    };
    try {
        const r = await fetch(`${API_BASE}/profile`, {
            method: 'POST',
            headers: { 
                'Authorization': `Bearer ${state.token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(data)
        });
        if (r.ok) {
            showNotification('Profile updated', 'check');
            await fetchUser();
        }
    } catch(e) {}
};

// ── Other Actions ───────────────────────────────────────────────────────────
window.runAutopilot = async function() {
    const btn = document.getElementById('run-autopilot-btn');
    btn.innerHTML = `${ICONS.loading} Analyzing...`;
    btn.disabled = true;

    try {
        const r = await fetch(`${API_BASE}/autopilot/run`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const d = await r.json();
        if (r.ok) {
            showNotification(`Success! Found ${d.leads_found} leads.`, 'check');
            await fetchUser();
            fetchDashboardData();
        } else {
            showNotification(d.detail || 'Autopilot failed', 'error');
        }
    } catch(e) {
        showNotification('Network error', 'error');
    } finally {
        btn.innerHTML = `🚀 Run Autopilot Scanners`;
        btn.disabled = false;
    }
};

window.sendLeadEmail = async function(id) {
    try {
        const r = await fetch(`${API_BASE}/email/send/${id}`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        if (r.ok) {
            showNotification('Email sent!', 'check');
            fetchLeads();
        } else {
            showNotification('SMTP Error', 'error');
        }
    } catch(e) {}
};

// ── Grok AI (via Backend API — zéro Puter.js) ─────────────────────────────
// Toute l'analyse IA passe par le backend (Grok) via /api/autopilot/v2/run
// Plus besoin de Puter.js ou Claude côté client.


// ── V2 : ONBOARDING & IA ENGINE ──────────────────────────────────────────────

async function checkOnboarding() {
    try {
        const r = await fetch(`${API_BASE}/onboarding/profile`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const p = await r.json();
        state.onboarding = p;
        const banner = document.getElementById('onboarding-banner');
        if (!p.sector && banner) {
            banner.classList.remove('hidden');
        } else if (banner) {
            banner.classList.add('hidden');
        }
    } catch(e) {}
}

window.openOnboardingModal = async function() {
    const modal = document.getElementById('modal-container');
    modal.classList.replace('hidden', 'flex');
    modal.innerHTML = `<div class="bg-dark-900 border border-dark-800 p-10 rounded-3xl max-w-2xl w-full shadow-2xl">${ICONS.loading} Loading options...</div>`;

    try {
        const r = await fetch(`${API_BASE}/onboarding/options`);
        const opt = await r.json();
        
        modal.innerHTML = `
            <div class="bg-dark-900 border border-dark-800 p-10 rounded-3xl max-w-2xl w-full max-h-[90vh] overflow-y-auto relative animate-in fade-in zoom-in duration-300">
                <button onclick="closeModal()" class="absolute top-6 right-6 text-neutral-500 hover:text-white">${ICONS.error}</button>
                <h2 class="text-3xl font-bold text-white mb-2">Configuration IA Régionale</h2>
                <p class="text-neutral-400 mb-8">Dites-nous ce que vous vendez et où, notre Agent IA s'occupe du reste.</p>
                
                <div class="space-y-6">
                    <div>
                        <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Votre Secteur d'Activité / Produit</label>
                        <input id="onb-sector" list="sectors-list" placeholder="ex: Vente de comptes Spotify Premium" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none focus:border-accent-500">
                        <datalist id="sectors-list">
                            ${opt.sectors_examples.map(s => `<option value="${s}">`).join('')}
                        </datalist>
                    </div>

                    <div class="grid grid-cols-2 gap-4">
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Région Cible</label>
                            <select id="onb-region" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none focus:border-accent-500">
                                ${Object.entries(opt.regions).map(([k,v]) => `<option value="${k}">${v.label}</option>`).join('')}
                            </select>
                        </div>
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Type de Cible</label>
                            <select id="onb-target" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none focus:border-accent-500">
                                ${Object.entries(opt.target_types).map(([k,v]) => `<option value="${k}">${v}</option>`).join('')}
                            </select>
                        </div>
                    </div>

                    <div>
                        <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">Pitch de vente court (utilisé par l'IA)</label>
                        <textarea id="onb-pitch" rows="3" placeholder="Nous proposons des comptes premium à prix réduit avec garantie 12 mois..." class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none resize-none focus:border-accent-500"></textarea>
                    </div>

                    <button onclick="saveOnboarding()" class="w-full bg-accent-500 text-dark-950 font-bold py-5 rounded-2xl hover:bg-accent-400 transition-all text-lg shadow-xl shadow-accent-500/20">
                        Activer l'Agent IA
                    </button>
                </div>
            </div>
        `;
    } catch(e) { closeModal(); }
};

window.saveOnboarding = async function() {
    const data = {
        sector: document.getElementById('onb-sector').value,
        region: document.getElementById('onb-region').value,
        target_type: document.getElementById('onb-target').value,
        pitch: document.getElementById('onb-pitch').value
    };
    if (!data.sector) return showNotification('Secteur requis', 'error');

    try {
        const r = await fetch(`${API_BASE}/onboarding/profile`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${state.token}`, 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        if (r.ok) {
            showNotification('Profil IA configuré !', 'check');
            closeModal();
            checkOnboarding();
        }
    } catch(e) {}
};

window.runAutopilotV2 = async function() {
    const btn = document.getElementById('run-autopilot-btn');
    const oldHtml = btn.innerHTML;
    
    if (state.user.credits <= 0) {
        return showNotification('Plus de crédits disponibles.', 'error');
    }

    btn.innerHTML = `${ICONS.loading} Pipeline IA en cours...`;
    btn.disabled = true;

    try {
        // Appel backend unique — tout le pipeline passe par le serveur (Grok IA)
        const r = await fetch(`${API_BASE}/autopilot/v2/run`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const d = await r.json();
        
        if (r.ok) {
            showNotification(`${d.ai_qualified || d.saved || 0} leads qualifiés par Grok IA !`, 'check');
            await fetchUser();
            await fetchDashboardData();
        } else {
            showNotification(d.detail || 'Erreur pipeline IA', 'error');
        }
    } catch(e) {
        console.error(e);
        showNotification('Erreur réseau: ' + (e.message || e), 'error');
    } finally {
        btn.innerHTML = oldHtml;
        btn.disabled = false;
    }
};

window.openEmailPreview = async function(id) {
    const modal = document.getElementById('modal-container');
    modal.classList.replace('hidden', 'flex');
    modal.innerHTML = `<div class="bg-dark-900 border border-dark-800 p-10 rounded-3xl max-w-3xl w-full shadow-2xl">${ICONS.loading} Chargement Intelligence Engine...</div>`;

    try {
        // Charger les données d'intelligence du lead
        const rIntel = await fetch(`${API_BASE}/leads/${id}/intelligence`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const intel = rIntel.ok ? await rIntel.json() : {};
        
        // Charger l'email preview
        const r = await fetch(`${API_BASE}/leads/${id}/email-preview`, {
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const d = await r.json();
        
        // Déterminer les 3 styles de messages
        const hasMsgs = intel.messages_direct || intel.messages_storytelling || intel.messages_solution;
        const recommended = intel.recommended_style || 'direct';
        
        // Sélectionner le message recommandé comme default dans le textarea
        let defaultBody = d.email_body || '';
        if (!defaultBody && hasMsgs) {
            defaultBody = intel[`messages_${recommended}`] || intel.messages_direct || '';
        }
        
        // Créer les tabs pour les 3 styles
        const styleLabels = {
            direct: '⚡ Direct', 
            storytelling: '📚 Storytelling', 
            solution_based: '💡 Solution'
        };
        
        modal.innerHTML = `
            <div class="bg-dark-900 border border-dark-800 p-8 rounded-3xl max-w-5xl w-full max-h-[90vh] overflow-y-auto relative">
                <button onclick="closeModal()" class="absolute top-6 right-6 text-neutral-500 hover:text-white">${ICONS.error}</button>
                
                <div class="flex items-center gap-3 mb-6">
                    <div class="px-2 py-0.5 bg-accent-500/10 text-accent-400 text-[10px] font-black rounded border border-accent-500/20 uppercase">Intelligence Engine v2</div>
                    <h2 class="text-2xl font-bold text-white">${d.lead_name || intel.name || 'Lead'}</h2>
                </div>

                <div class="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
                    <div class="lg:col-span-2 space-y-4">
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-1 block">Objet de l'Email</label>
                            <input id="edit-subject" value="${(d.email_subject || '').replace(/"/g, '&quot;')}" class="w-full bg-dark-950 border border-dark-800 p-4 rounded-xl text-white outline-none focus:border-accent-500">
                        </div>
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-1 block">Corps du Message</label>
                            <textarea id="edit-body" rows="10" class="w-full bg-dark-950 border border-dark-800 p-5 rounded-xl text-white outline-none focus:border-accent-500 font-serif leading-relaxed">${defaultBody}</textarea>
                        </div>
                        
                        ${hasMsgs ? `
                        <div>
                            <label class="text-[10px] font-black text-neutral-500 uppercase mb-2 block">🎯 Styles générés par l'Intelligence Engine</label>
                            <div class="flex gap-2 flex-wrap">
                                ${['direct','storytelling','solution_based'].map(style => {
                                    const isReco = style === recommended;
                                    const label = styleLabels[style];
                                    const hasContent = intel[`messages_${style}`];
                                    if (!hasContent) return '';
                                    return `<button onclick="document.getElementById('edit-body').value = decodeURIComponent('${encodeURIComponent(hasContent)}')" 
                                        class="text-xs px-4 py-2 rounded-lg border transition-all ${isReco ? 'bg-accent-500/20 border-accent-500/40 text-accent-400 font-bold' : 'bg-dark-800 border-dark-700 text-neutral-400 hover:border-accent-500/30'}"
                                        title="${isReco ? 'Style recommandé' : ''}">
                                        ${label} ${isReco ? '★' : ''}
                                    </button>`;
                                }).join('')}
                            </div>
                        </div>` : ''}
                    </div>
                    
                    <div class="space-y-4">
                        <div class="bg-dark-950 border border-dark-800 p-5 rounded-2xl">
                            <h4 class="text-xs font-black text-neutral-500 uppercase mb-4 tracking-widest">🧠 Intelligence Engine</h4>
                            <div class="space-y-3">
                                <div class="flex justify-between items-center">
                                    <span class="text-[10px] text-neutral-600 uppercase">Score</span>
                                    <span class="text-xl font-bold text-accent-400">${intel.score || d.context?.score || 0}%</span>
                                </div>
                                <div class="flex justify-between items-center">
                                    <span class="text-[10px] text-neutral-600 uppercase">Intent</span>
                                    <span class="text-xs font-bold ${intel.intent_level === 'high' ? 'text-red-400' : intel.intent_level === 'medium' ? 'text-yellow-400' : 'text-neutral-500'}">${(intel.intent_level || 'low').toUpperCase()}</span>
                                </div>
                                <div class="flex justify-between items-center">
                                    <span class="text-[10px] text-neutral-600 uppercase">Confidence</span>
                                    <span class="text-xs font-bold text-neutral-300">${(intel.confidence || 'low').toUpperCase()}</span>
                                </div>
                                <div class="flex justify-between items-center">
                                    <span class="text-[10px] text-neutral-600 uppercase">Budget</span>
                                    <span class="text-xs text-neutral-400">${intel.estimated_budget || 'N/A'}</span>
                                </div>
                                <div class="pt-2 border-t border-dark-800">
                                    <span class="text-[10px] text-neutral-600 uppercase block mb-1">Explication</span>
                                    <p class="text-xs text-neutral-400 italic leading-normal">${intel.score_explanation || intel.relevance_reason || d.context?.reason || ''}</p>
                                </div>
                                ${intel.detected_signals && intel.detected_signals.length > 0 ? `
                                <div class="pt-2 border-t border-dark-800">
                                    <span class="text-[10px] text-neutral-600 uppercase block mb-2">Signaux détectés</span>
                                    <div class="flex flex-wrap gap-1">
                                        ${intel.detected_signals.slice(0, 5).map(s => 
                                            `<span class="text-[9px] px-1.5 py-0.5 rounded ${s.weight > 0 ? 'bg-green-500/10 text-green-400' : 'bg-red-500/10 text-red-400'}">${s.signal}</span>`
                                        ).join('')}
                                    </div>
                                </div>` : ''}
                            </div>
                        </div>
                        
                        <div class="space-y-3">
                            <button onclick="saveAndApproveEmail(${id})" class="w-full bg-accent-500 text-dark-950 font-bold py-4 rounded-xl hover:bg-accent-400 transition-all flex items-center justify-center gap-2">
                                ${ICONS.check} Approuver & Envoyer
                            </button>
                            <button onclick="saveEmailEdit(${id})" class="w-full bg-dark-800 text-white font-bold py-4 rounded-xl hover:bg-dark-700 transition-all">
                                Enregistrer brouillon
                            </button>
                            <button onclick="regenerateEmail(${id})" class="w-full border border-dark-800 hover:border-accent-500/50 text-neutral-400 hover:text-accent-400 text-xs py-3 rounded-xl transition-all flex items-center justify-center gap-2">
                                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path></svg>
                                Regénérer via Grok IA
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    } catch(e) {
        console.error(e);
        modal.innerHTML = `<div class="bg-dark-900 border border-dark-800 p-10 rounded-3xl max-w-3xl text-center"><p class="text-red-400">Erreur: ${e.message}</p><button onclick="closeModal()" class="mt-4 text-neutral-400">Fermer</button></div>`;
    }
};

window.regenerateEmail = async function(id) {
    showNotification('Regénération via Grok IA...', 'check');
    try {
        const r = await fetch(`${API_BASE}/leads/${id}/email-regenerate`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${state.token}` }
        });
        const d = await r.json();
        if (r.ok && d.email) {
            document.getElementById('edit-subject').value = d.email.email_subject || d.email.subject || '';
            document.getElementById('edit-body').value = d.email.email_body || d.email.body || '';
            showNotification('Email regénéré par Grok !', 'check');
        } else {
            showNotification('Erreur Grok', 'error');
        }
    } catch(e) {
        showNotification('Erreur de regénération', 'error');
    }
};

window.saveEmailEdit = async function(id) {
    const data = {
        email_subject: document.getElementById('edit-subject').value,
        email_body: document.getElementById('edit-body').value
    };
    try {
        await fetch(`${API_BASE}/leads/${id}/email-preview`, {
            method: 'PATCH',
            headers: { 'Authorization': `Bearer ${state.token}`, 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        showNotification('Brouillon enregistré', 'check');
    } catch(e) {}
};

window.saveAndApproveEmail = async function(id) {
    await saveEmailEdit(id);
    try {
        const r = await fetch(`${API_BASE}/leads/${id}/email-approve`, {
            method: 'POST', headers: { 'Authorization': `Bearer ${state.token}` }
        });
        if (r.ok) {
            showNotification('Email approuvé pour envoi !', 'check');
            closeModal();
            fetchLeads();
        }
    } catch(e) {}
};

window.closeModal = function() {
    const modal = document.getElementById('modal-container');
    modal.classList.replace('flex', 'hidden');
    modal.innerHTML = '';
};

// ── UI Helpers ──────────────────────────────────────────────────────────────
function showNotification(text, icon) {
    const el = document.getElementById('notification');
    document.getElementById('notif-icon').innerHTML = ICONS[icon] || '•';
    document.getElementById('notif-text').innerText = text;
    
    el.classList.remove('translate-y-20');
    setTimeout(() => el.classList.add('translate-y-20'), 4000);
}

async function renderPricing() {
    const grid = document.getElementById('pricing-grid');
    if (!grid) return;
    grid.innerHTML = `<div class="col-span-3 py-20 text-center">${ICONS.loading}</div>`;
    try {
        const r = await fetch(`${API_BASE}/billing/plans`);
        const plans = await r.json();
        grid.innerHTML = Object.entries(plans).map(([key, p]) => `
            <div class="bg-dark-900 border ${key === 'pro' ? 'border-accent-500 ring-2 ring-accent-500/20' : 'border-dark-800'} p-10 rounded-3xl flex flex-col transition-all">
                <h3 class="text-2xl font-bold text-white mb-2">${p.name}</h3>
                <div class="text-4xl font-bold text-white mb-6">$${p.price_usd}</div>
                <button onclick="handleUpgrade('${key}')" class="w-full ${key === 'pro' ? 'bg-accent-500 text-dark-950 font-bold' : 'bg-dark-800 text-white'} py-4 rounded-xl">
                    Select Plan
                </button>
            </div>
        `).join('');
    } catch(e) {}
}

window.handleUpgrade = async function(plan) {
    if (!state.token) return showSection('login');
    try {
        const r = await fetch(`${API_BASE}/billing/upgrade`, {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${state.token}` 
            },
            body: JSON.stringify({ 
                plan: plan,
                success_url: window.location.origin,
                cancel_url: window.location.origin
            })
        });
        const d = await r.json();
        if (d.url) window.location.href = d.url;
    } catch(e) {}
};

// ── Bootstrap ───────────────────────────────────────────────────────────────
init();
