import os
import random
from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = 'studio-x-premium-secure-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///studio_x_v4.db'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)
app.config['UPLOAD_FOLDER'] = 'static/uploads'
db = SQLAlchemy(app)

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50))
    phone = db.Column(db.String(15), unique=True)
    total_score = db.Column(db.Integer, default=0)
    bio = db.Column(db.String(200), default="Hello, I'm using Studio X!")
    avatar = db.Column(db.String(200), nullable=True)
    is_admin = db.Column(db.Boolean, default=False)

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    author = db.Column(db.String(50))
    content = db.Column(db.Text)
    img = db.Column(db.String(200), nullable=True)
    time = db.Column(db.DateTime, default=datetime.utcnow)

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender = db.Column(db.String(50))
    receiver = db.Column(db.String(50))
    msg = db.Column(db.Text)
    time = db.Column(db.DateTime, default=datetime.utcnow)

@app.route('/')
def index():
    if 'user_phone' in session:
        return render_template_string(UI, logged_in=True, current_user=session.get('user_name'))
    return render_template_string(UI, logged_in=False)

@app.route('/api/auth', methods=['POST'])
def auth():
    data = request.json
    u = data.get('username', '').strip()
    p = data.get('phone', '').strip()
    if not u or not p: return jsonify({'ok': False})
    user = User.query.filter_by(phone=p).first()
    if not user:
        is_adm = True if u.lower() == 'admin' else False
        user = User(username=u, phone=p, is_admin=is_adm)
        db.session.add(user)
        db.session.commit()
    session.permanent = True
    session['user_phone'] = user.phone
    session['user_name'] = user.username
    return jsonify({'ok': True, 'is_admin': user.is_admin, 'user': {'name': user.username, 'bio': user.bio, 'avatar': user.avatar}})

@app.route('/api/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/api/profile/update', methods=['POST'])
def update_profile():
    u = User.query.filter_by(phone=session.get('user_phone')).first()
    if u:
        u.bio = request.form.get('bio')
        file = request.files.get('avatar')
        if file:
            fname = secure_filename(f"av_{u.username}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))
            u.avatar = fname
        db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/feed', methods=['GET', 'POST'])
def feed():
    if request.method == 'POST':
        content = request.form.get('content')
        file = request.files.get('image')
        fname = secure_filename(f"f_{datetime.now().timestamp()}_{file.filename}") if file else None
        if file: file.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))
        db.session.add(Post(author=session.get('user_name'), content=content, img=fname))
        db.session.commit()
        return jsonify({'ok': True})
    posts = Post.query.order_by(Post.time.desc()).all()
    return jsonify([{'author': p.author, 'content': p.content, 'img': p.img} for p in posts])

@app.route('/api/chat', methods=['GET', 'POST'])
def chat():
    curr = session.get('user_name')
    if request.method == 'POST':
        msg, target = request.form.get('msg'), request.form.get('receiver')
        db.session.add(ChatMessage(sender=curr, receiver=target, msg=msg))
        db.session.commit()
        return jsonify({'ok': True})
    target = request.args.get('target', 'Admin')
    msgs = ChatMessage.query.filter(((ChatMessage.sender == curr) & (ChatMessage.receiver == target)) | ((ChatMessage.sender == target) & (ChatMessage.receiver == curr))).order_by(ChatMessage.time.asc()).all()
    return jsonify([{'sender': m.sender, 'msg': m.msg} for m in msgs])

@app.route('/api/chat/users')
def chat_users():
    senders = db.session.query(ChatMessage.sender).distinct().all()
    receivers = db.session.query(ChatMessage.receiver).distinct().all()
    all_u = set([u[0] for u in senders + receivers if u[0] != 'Admin'])
    return jsonify(list(all_u))

@app.route('/api/quiz/update_score', methods=['POST'])
def quiz_update_score():
    u = User.query.filter_by(phone=session.get('user_phone')).first()
    if u:
        u.total_score += request.json.get('points', 0)
        db.session.commit()
    return jsonify({'ok': True})

@app.route('/api/board')
def board():
    users = User.query.order_by(User.total_score.desc()).limit(10).all()
    return jsonify([{'name': u.username, 'score': u.total_score} for u in users])

UI = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Studio X - Premium</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <style>
        body { background: #0b0e14; color: #e2e8f0; font-family: sans-serif; overflow: hidden; height: 100vh; }
        .screen { display: none; height: calc(100vh - 70px); overflow-y: auto; padding: 15px; position: relative; z-index: 10; }
        .active-screen { display: block !important; }
        .nav-bar { position: fixed; bottom: 0; width: 100%; background: #161b22; display: flex; padding: 12px 0; border-top: 1px solid #30363d; z-index: 100; }
        .nav-item { flex: 1; text-align: center; color: #8b949e; font-size: 10px; cursor: pointer; }
        .nav-item.active { color: #58a6ff; }
        .card { background: rgba(22, 27, 34, 0.85); backdrop-filter: blur(5px); padding: 15px; border-radius: 15px; border: 1px solid #30363d; margin-bottom: 10px; }
        .bubble-me { background: #1d4ed8; border-radius: 12px 12px 0 12px; padding: 8px 12px; align-self: flex-end; }
        .bubble-other { background: #334155; border-radius: 12px 12px 12px 0; padding: 8px 12px; align-self: flex-start; }
        #notify-box { position: fixed; top: -100px; left: 50%; transform: translateX(-50%); background: rgba(88, 166, 255, 0.2); backdrop-filter: blur(12px); color: white; padding: 12px 30px; border-radius: 20px; font-weight: bold; z-index: 9999; transition: all 0.5s; border: 1px solid rgba(255, 255, 255, 0.2); min-width: 220px; }
        #notify-box.show { top: 30px; }
        .bg-animate { position: fixed; top: 0; left: 0; width: 100%; height: 100%; z-index: 1; overflow: hidden; background: #0b0e14; }
        .circle { position: absolute; border-radius: 50%; background: rgba(59, 130, 246, 0.05); animation: move 20s infinite linear; }
        @keyframes move { from { transform: translateY(100vh) scale(0.5); opacity: 0; } to { transform: translateY(-10vh) scale(1.5); opacity: 0.3; } }
        .glass-box { background: rgba(255, 255, 255, 0.03); backdrop-filter: blur(15px); border: 1px solid rgba(255, 255, 255, 0.1); }
    </style>
</head>
<body>
    <div id="notify-box">Success!</div>
    <div class="bg-animate" id="bg-anim"></div>

    {% if not logged_in %}
    <div id="login-screen" class="fixed inset-0 z-[5000] flex flex-col items-center justify-center p-8">
        <div class="glass-box p-10 rounded-[30px] w-full max-w-sm text-center shadow-2xl">
            <h1 class="text-4xl font-black mb-10 text-blue-500 italic tracking-tighter">STUDIO X</h1>
            <div class="space-y-4">
                <input id="u-name" class="w-full p-4 bg-white/5 rounded-2xl border border-white/10 outline-none text-white text-center" placeholder="Enter Full Name">
                <input id="u-phone" class="w-full p-4 bg-white/5 rounded-2xl border border-white/10 outline-none text-white text-center" placeholder="Phone Number">
                <button onclick="login()" class="w-full bg-blue-600 hover:bg-blue-500 p-4 rounded-2xl font-bold shadow-lg shadow-blue-900/20 transition-all mt-4">GET STARTED</button>
            </div>
        </div>
    </div>
    {% else %}
    <div id="feed-screen" class="screen"><div class="card"><textarea id="f-text" class="w-full bg-transparent outline-none h-12 text-sm" placeholder="Post something..."></textarea><div class="flex justify-between mt-2"><label class="cursor-pointer"><i class="fas fa-image text-xl text-slate-400"></i><input type="file" id="f-img" class="hidden"></label><button onclick="postFeed()" class="bg-blue-600 px-4 py-1 rounded-lg text-xs font-bold">POST</button></div></div><div id="feed-data"></div></div>
    <div id="list-screen" class="screen"><h2 class="font-bold mb-4">Messages</h2><div id="user-list"></div></div>
    <div id="chat-screen" class="screen"><div class="flex items-center gap-3 mb-4 bg-slate-800 p-3 rounded-xl"><button onclick="backToSupport()"><i class="fas fa-arrow-left"></i></button><span id="chat-with-name" class="font-bold text-sm">Support Chat</span></div><div id="chat-data" class="flex flex-col gap-3 mb-28"></div><div class="fixed bottom-[75px] left-0 w-full p-2 bg-[#0b0e14]"><div class="flex gap-2 bg-slate-900 p-1 rounded-2xl border border-slate-800"><input id="c-msg" class="flex-1 bg-transparent p-3 text-sm outline-none" placeholder="Write a message..."><button onclick="sendChat()" class="bg-blue-600 w-12 h-12 rounded-xl"><i class="fas fa-paper-plane"></i></button></div></div></div>
    <div id="quiz-screen" class="screen"><div id="quiz-intro" class="card text-center py-12 px-6"><h2 class="text-3xl font-black mb-6 text-blue-400">QUIZ BATTLE</h2><button onclick="startQuiz()" class="w-full bg-gradient-to-r from-blue-600 to-indigo-600 py-4 rounded-2xl font-black text-lg">DIVE INTO THE BATTLE</button></div><div id="quiz-active" class="hidden"><div class="flex justify-between items-center mb-6"><div class="bg-slate-800 px-4 py-2 rounded-xl border border-slate-700 font-bold text-orange-400"><span id="q-timer">05:00</span></div><div class="font-bold text-blue-400" id="q-count"></div></div><div class="card min-h-[180px] flex items-center justify-center text-center px-4"><h3 id="q-text" class="text-xl font-bold"></h3></div><div id="q-options" class="grid gap-3 mt-4"></div></div><div id="quiz-finished" class="hidden text-center"><div class="card"><h2 class="text-2xl font-black text-blue-400 mb-2">BATTLE RESULT</h2><p class="text-5xl font-black my-6" id="final-score">0</p><button onclick="showTab('board')" class="w-full bg-blue-600 p-4 rounded-xl font-bold">GO TO LEADERBOARD</button></div></div></div>
    <div id="board-screen" class="screen"><h2 class="font-bold mb-4">Top Players</h2><div id="board-data"></div></div>
    <div id="settings-screen" class="screen"><h2 class="font-bold mb-4">Profile Settings</h2><div class="card text-center"><div class="w-20 h-20 bg-slate-700 rounded-full mx-auto mb-4 overflow-hidden border-2 border-blue-500"><img id="p-avatar" src="" class="w-full h-full object-cover"></div><p id="p-name" class="font-bold mb-1"></p><p id="p-bio-text" class="text-xs text-slate-400 mb-4"></p><input type="file" id="up-avatar" class="hidden" onchange="updateProfile()"><button onclick="document.getElementById('up-avatar').click()" class="bg-slate-800 text-xs px-4 py-2 rounded-lg mb-4">Change Avatar</button><textarea id="up-bio" class="w-full bg-slate-900 p-3 rounded-xl text-xs outline-none border border-slate-800" placeholder="Write bio..."></textarea><button onclick="updateProfile()" class="bg-blue-600 w-full mt-2 py-2 rounded-xl text-xs font-bold">SAVE CHANGES</button><a href="/api/logout" class="block w-full mt-6 text-red-500 text-xs font-bold uppercase tracking-widest">Logout Account</a></div></div>
    
    <nav id="navbar" class="nav-bar"><div class="nav-item active" onclick="showTab('feed', this)"><i class="fas fa-home"></i><br>Feed</div><div class="nav-item" onclick="handleSupportTab(this)"><i class="fas fa-comments"></i><br>Support</div><div class="nav-item" onclick="showTab('quiz', this)"><i class="fas fa-bolt"></i><br>Quiz</div><div class="nav-item" onclick="showTab('board', this)"><i class="fas fa-trophy"></i><br>Rank</div><div class="nav-item" onclick="showTab('settings', this)"><i class="fas fa-cog"></i><br>Settings</div></nav>
    {% endif %}

    <script>
        let myUser = "{{ current_user if current_user else '' }}", isAdmin = false, chatTarget = "Admin", timer;
        let questions = [{q: "Which planet is Red?", o: ["Mars","Jupiter","Venus"], a: "Mars"},{q: "10 + 20?", o: ["20","30","40"], a: "30"},{q: "Developer of Studio X?", o: ["OpenAI","Google","Gemini"], a: "Gemini"}];
        let currentQ = 0, quizScore = 0;

        function notify(msg) { let n = document.getElementById('notify-box'); n.innerText = msg; n.classList.add('show'); setTimeout(() => n.classList.remove('show'), 3000); }
        
        async function login() {
            let u = document.getElementById('u-name').value;
            let p = document.getElementById('u-phone').value;
            if(!u || !p) return notify("Fill all fields");
            const r = await fetch('/api/auth', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({username:u, phone:p})});
            const d = await r.json();
            if(d.ok) window.location.reload();
        }

        async function updateProfile() {
            const fd = new FormData(); fd.append('bio', document.getElementById('up-bio').value);
            if(document.getElementById('up-avatar').files[0]) fd.append('avatar', document.getElementById('up-avatar').files[0]);
            await fetch('/api/profile/update', {method:'POST', body:fd}); notify("Profile Updated!");
        }

        function handleSupportTab(el) { clearInterval(timer); if(isAdmin) { showTab('list', el); loadUserList(); } else { chatTarget = "Admin"; showTab('chat', el); startChat(); } }
        async function loadUserList() { const r = await fetch('/api/chat/users'); const users = await r.json(); document.getElementById('user-list').innerHTML = users.map(u => `<div class="card flex justify-between" onclick="openChat('${u}')">@${u} <i class="fas fa-chevron-right"></i></div>`).join(''); }
        function openChat(u) { chatTarget = u; showTab('chat'); startChat(); }
        function startChat() { document.getElementById('chat-with-name').innerText = "Chat with " + chatTarget; loadChat(); clearInterval(timer); timer = setInterval(loadChat, 3000); }
        async function sendChat() { const fd = new FormData(); fd.append('msg', document.getElementById('c-msg').value); fd.append('receiver', chatTarget); await fetch('/api/chat', {method:'POST', body:fd}); document.getElementById('c-msg').value=''; loadChat(); }
        async function loadChat() { const r = await fetch(`/api/chat?target=${chatTarget}`); const d = await r.json(); document.getElementById('chat-data').innerHTML = d.map(m => `<div class="flex flex-col ${m.sender === myUser ? 'items-end' : 'items-start'}"><div class="${m.sender === myUser ? 'bubble-me' : 'bubble-other'}"><p class="text-sm text-white">${m.msg}</p></div></div>`).join(''); }
        
        function startQuiz() { currentQ = 0; quizScore = 0; document.getElementById('quiz-intro').classList.add('hidden'); document.getElementById('quiz-active').classList.remove('hidden'); showNextQ(); }
        function showNextQ() { if(currentQ >= questions.length) { finishQuiz(); return; } let q = questions[currentQ]; document.getElementById('q-text').innerText = q.q; document.getElementById('q-options').innerHTML = q.o.map(opt => `<button onclick="ansQ('${opt}')" class="bg-slate-800 p-4 rounded-xl border border-slate-700 text-left">${opt}</button>`).join(''); }
        function ansQ(opt) { if(opt === questions[currentQ].a) quizScore++; else quizScore--; currentQ++; showNextQ(); }
        async function finishQuiz() { await fetch('/api/quiz/update_score', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({points: quizScore})}); document.getElementById('quiz-active').classList.add('hidden'); document.getElementById('quiz-finished').classList.remove('hidden'); document.getElementById('final-score').innerText = quizScore; }
        
        async function postFeed() { const fd = new FormData(); fd.append('content', document.getElementById('f-text').value); if(document.getElementById('f-img').files[0]) fd.append('image', document.getElementById('f-img').files[0]); await fetch('/api/feed', {method:'POST', body:fd}); document.getElementById('f-text').value=''; loadFeed(); }
        async function loadFeed() { const r = await fetch('/api/feed'); const d = await r.json(); document.getElementById('feed-data').innerHTML = d.map(p => `<div class="card"><div class="font-bold text-blue-400 text-xs mb-1">@${p.author}</div><p class="text-sm mb-3">${p.content}</p>${p.img ? `<img src="/static/uploads/${p.img}" class="w-full rounded-xl">` : ''}</div>`).join(''); }
        async function loadBoard() { const r = await fetch('/api/board'); const d = await r.json(); document.getElementById('board-data').innerHTML = d.map((u, i) => `<div class="card flex justify-between"><span>#${i+1} @${u.name}</span><span>${u.score} pts</span></div>`).join(''); }
        function backToSupport() { clearInterval(timer); if(isAdmin) showTab('list'); else showTab('feed'); }
        function showTab(id, el) { 
            document.querySelectorAll('.screen').forEach(s => s.classList.remove('active-screen')); 
            const sc = document.getElementById(id+'-screen');
            if(sc) sc.classList.add('active-screen'); 
            if(el) { document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active')); el.classList.add('active'); } 
            if(id === 'feed') loadFeed(); if(id === 'board') loadBoard(); 
        }

        const bg = document.getElementById('bg-anim'); for(let i=0; i<12; i++) { let c = document.createElement('div'); c.className='circle'; c.style.left = Math.random()*100 + '%'; c.style.width = c.style.height = (Math.random()*70+30)+'px'; c.style.animationDelay = Math.random()*15 + 's'; bg.appendChild(c); }
        if(myUser) loadFeed();
    </script>
</body>
</html>
'''

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
