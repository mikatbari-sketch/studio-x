import os
import random
from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = 'studio-x-premium-final-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///studio_x_v8.db'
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

@app.route('/manifest.json')
def manifest():
    return jsonify({
        "short_name": "StudioX",
        "name": "Studio X Premium",
        "icons": [{"src": "https://cdn-icons-png.flaticon.com/512/2583/2583158.png", "sizes": "512x512", "type": "image/png"}],
        "start_url": "/",
        "background_color": "#0b0e14",
        "theme_color": "#3b82f6",
        "display": "standalone"
    })

@app.route('/')
def index():
    if 'user_phone' in session:
        return render_template_string(UI, logged_in=True, current_user=session.get('user_name'))
    return render_template_string(UI, logged_in=False)

@app.route('/api/auth', methods=['POST'])
def auth():
    try:
        data = request.json
        u, p = data.get('username', '').strip(), data.get('phone', '').strip()
        if not u or not p: return jsonify({'ok': False})
        user = User.query.filter_by(phone=p).first()
        if not user:
            is_adm = True if u.lower() == 'admin' else False
            user = User(username=u, phone=p, is_admin=is_adm)
            db.session.add(user)
            db.session.commit()
        session.permanent = True
        session['user_phone'], session['user_name'] = user.phone, user.username
        return jsonify({'ok': True})
    except:
        db.session.rollback()
        return jsonify({'ok': False})

@app.route('/api/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/api/feed', methods=['GET', 'POST'])
def feed():
    if request.method == 'POST':
        content = request.form.get('content')
        db.session.add(Post(author=session.get('user_name'), content=content))
        db.session.commit()
        return jsonify({'ok': True})
    posts = Post.query.order_by(Post.time.desc()).all()
    return jsonify([{'author': p.author, 'content': p.content} for p in posts])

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
    <title>Studio X</title>
    <link rel="manifest" href="/manifest.json">
    <meta name="mobile-web-app-capable" content="yes">
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <style>
        body { background: #0b0e14; color: #e2e8f0; font-family: sans-serif; overflow: hidden; height: 100vh; }
        .screen { display: none; height: calc(100vh - 70px); overflow-y: auto; padding: 15px; position: relative; z-index: 10; }
        .active-screen { display: block !important; }
        .nav-bar { position: fixed; bottom: 0; width: 100%; background: #161b22; display: flex; padding: 12px 0; border-top: 1px solid #30363d; z-index: 100; }
        .nav-item { flex: 1; text-align: center; color: #8b949e; font-size: 10px; cursor: pointer; }
        .nav-item.active { color: #3b82f6; }
        .card { background: rgba(22, 27, 34, 0.7); backdrop-filter: blur(10px); padding: 15px; border-radius: 15px; border: 1px solid #30363d; margin-bottom: 10px; }
        .bubble-me { background: #1d4ed8; border-radius: 12px 12px 0 12px; padding: 8px 12px; align-self: flex-end; }
        .bubble-other { background: #334155; border-radius: 12px 12px 12px 0; padding: 8px 12px; align-self: flex-start; }
        .bg-animate { position: fixed; top: 0; left: 0; width: 100%; height: 100%; z-index: 1; background: #0b0e14; }
        .circle { position: absolute; border-radius: 50%; background: rgba(59, 130, 246, 0.08); filter: blur(30px); animation: move 20s infinite linear; }
        @keyframes move { 0% { transform: translate(0,0); } 50% { transform: translate(30px, 50px); } 100% { transform: translate(0,0); } }
    </style>
</head>
<body>
    <div class="bg-animate" id="bg-anim"></div>
    {% if not logged_in %}
    <div class="fixed inset-0 z-[5000] flex items-center justify-center p-8">
        <div class="card w-full max-w-sm text-center border-white/20">
            <h1 class="text-4xl font-black mb-10 text-blue-500 italic">STUDIO X</h1>
            <input id="u-name" class="w-full p-4 mb-4 bg-white/5 rounded-2xl border border-white/10 outline-none text-white text-center" placeholder="Full Name">
            <input id="u-phone" class="w-full p-4 mb-6 bg-white/5 rounded-2xl border border-white/10 outline-none text-white text-center" placeholder="Phone Number">
            <button onclick="login()" class="w-full bg-blue-600 p-4 rounded-2xl font-bold">GET STARTED</button>
        </div>
    </div>
    {% else %}
    <div id="feed-screen" class="screen active-screen">
        <div class="card"><textarea id="f-text" class="w-full bg-transparent outline-none h-12 text-sm" placeholder="Post something..."></textarea>
        <button onclick="postFeed()" class="bg-blue-600 px-4 py-1 rounded-lg text-xs font-bold mt-2">POST</button></div>
        <div id="feed-data"></div>
    </div>
    <div id="chat-screen" class="screen">
        <div id="chat-data" class="flex flex-col gap-3 mb-20"></div>
        <div class="fixed bottom-[75px] left-0 w-full p-2 bg-[#0b0e14]">
            <div class="flex gap-2 bg-slate-900 p-1 rounded-2xl"><input id="c-msg" class="flex-1 bg-transparent p-3 text-sm outline-none" placeholder="Message..."><button onclick="sendChat()" class="bg-blue-600 w-12 h-12 rounded-xl"><i class="fas fa-paper-plane"></i></button></div>
        </div>
    </div>
    <div id="quiz-screen" class="screen text-center">
        <div id="quiz-intro" class="card py-10"><h2 class="text-2xl font-black mb-6 text-blue-400">QUIZ BATTLE</h2><button onclick="startQuiz()" class="w-full bg-blue-600 py-4 rounded-xl font-bold">START</button></div>
        <div id="quiz-active" class="hidden"><div id="q-text" class="card text-lg font-bold min-h-[100px] flex items-center justify-center"></div><div id="q-options" class="grid gap-3 mt-4"></div></div>
    </div>
    <div id="board-screen" class="screen"><div id="board-data"></div></div>
    <div id="settings-screen" class="screen"><div class="card text-center"><p class="mb-4">{{ current_user }}</p><a href="/api/logout" class="text-red-500 font-bold">LOGOUT</a></div></div>
    
    <nav class="nav-bar">
        <div class="nav-item active" onclick="showTab('feed', this)"><i class="fas fa-home"></i><br>Feed</div>
        <div class="nav-item" onclick="showTab('chat', this); startChat();"><i class="fas fa-comments"></i><br>Support</div>
        <div class="nav-item" onclick="showTab('quiz', this)"><i class="fas fa-bolt"></i><br>Quiz</div>
        <div class="nav-item" onclick="showTab('board', this)"><i class="fas fa-trophy"></i><br>Rank</div>
        <div class="nav-item" onclick="showTab('settings', this)"><i class="fas fa-cog"></i><br>Settings</div>
    </nav>
    {% endif %}

    <script>
        let myUser = "{{ current_user }}", chatTimer, currentQ = 0, quizScore = 0;
        let questions = [{q: "Capital of France?", o: ["Paris","London","Berlin"], a: "Paris"},{q: "2+2?", o: ["3","4","5"], a: "4"}];
        async function login() {
            let u = document.getElementById('u-name').value, p = document.getElementById('u-phone').value;
            if(!u || !p) return alert("Required");
            const r = await fetch('/api/auth', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({username:u, phone:p})});
            if((await r.json()).ok) window.location.reload();
        }
        function showTab(id, el) {
            clearInterval(chatTimer);
            document.querySelectorAll('.screen').forEach(s => s.classList.remove('active-screen'));
            document.getElementById(id+'-screen').classList.add('active-screen');
            if(el) { document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active')); el.classList.add('active'); }
            if(id === 'feed') loadFeed(); if(id === 'board') loadBoard();
        }
        async function postFeed() {
            const fd = new FormData(); fd.append('content', document.getElementById('f-text').value);
            await fetch('/api/feed', {method:'POST', body:fd}); document.getElementById('f-text').value=''; loadFeed();
        }
        async function loadFeed() {
            const r = await fetch('/api/feed'); const d = await r.json();
            document.getElementById('feed-data').innerHTML = d.map(p => `<div class="card"><div class="text-blue-400 text-xs font-bold">@${p.author}</div><p class="text-sm">${p.content}</p></div>`).join('');
        }
        function startChat() { loadChat(); chatTimer = setInterval(loadChat, 3000); }
        async function sendChat() {
            const fd = new FormData(); fd.append('msg', document.getElementById('c-msg').value); fd.append('receiver', 'Admin');
            await fetch('/api/chat', {method:'POST', body:fd}); document.getElementById('c-msg').value=''; loadChat();
        }
        async function loadChat() {
            const r = await fetch('/api/chat?target=Admin'); const d = await r.json();
            document.getElementById('chat-data').innerHTML = d.map(m => `<div class="flex flex-col ${m.sender === myUser ? 'items-end' : 'items-start'}"><div class="${m.sender === myUser ? 'bubble-me' : 'bubble-other'} text-sm">${m.msg}</div></div>`).join('');
        }
        function startQuiz() { currentQ = 0; quizScore = 0; document.getElementById('quiz-intro').classList.add('hidden'); document.getElementById('quiz-active').classList.remove('hidden'); showNextQ(); }
        function showNextQ() {
            if(currentQ >= questions.length) { finishQuiz(); return; }
            let q = questions[currentQ]; document.getElementById('q-text').innerText = q.q;
            document.getElementById('q-options').innerHTML = q.o.map(opt => `<button onclick="ansQ('${opt}')" class="card w-full text-left">${opt}</button>`).join('');
        }
        function ansQ(opt) { if(opt === questions[currentQ].a) quizScore++; currentQ++; showNextQ(); }
        async function finishQuiz() { 
            await fetch('/api/quiz/update_score', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({points: quizScore})});
            alert("Score: " + quizScore); showTab('board');
        }
        async function loadBoard() {
            const r = await fetch('/api/board'); const d = await r.json();
            document.getElementById('board-data').innerHTML = d.map((u, i) => `<div class="card flex justify-between"><span>#${i+1} @${u.name}</span><span>${u.score} pts</span></div>`).join('');
        }
        const bg = document.getElementById('bg-anim'); for(let i=0; i<10; i++) { let c = document.createElement('div'); c.className='circle'; c.style.left = Math.random()*100 + '%'; c.style.top = Math.random()*100 + '%'; c.style.width = c.style.height = (Math.random()*100+50)+'px'; bg.appendChild(c); }
        window.onload = () => { if(document.getElementById('feed-data')) loadFeed(); };
    </script>
</body>
</html>
'''

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
