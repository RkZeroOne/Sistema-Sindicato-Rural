from flask import Flask, render_template, request, redirect, flash, session, url_for
from flask_mysqldb import MySQL
import os
from functools import wraps
from flask import send_from_directory

app = Flask(__name__)
app.secret_key = 's3cr3t'  # Chave secreta para mensagens flash e sessão

# Configurações do MySQL
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'Minatojs22@@'
app.config['MYSQL_DB'] = 'sindicato_rural'

mysql = MySQL(app)

# Função para verificar se o usuário está logado
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Por favor, faça login para acessar esta página', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Função para verificar se o usuário é administrador
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Por favor, faça login para acessar esta página', 'danger')
            return redirect(url_for('login'))
        if session.get('is_admin') != 1:
            flash('Acesso restrito para administradores', 'danger')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated_function

# Rota para a página inicial (login)
@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

# Rota para login
# Adicione estes imports no topo do arquivo
import os
from werkzeug.utils import secure_filename
from datetime import datetime

# Adicione esta configuração após a configuração do MySQL
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static/images/profiles')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Verifique se a pasta existe, se não, crie-a
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Função para verificar extensões de arquivo permitidas
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Modifique a rota de login para incluir a foto de perfil na sessão
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Verificar se é o admin principal (Rikelme)
        if username == 'Rikelme' and password == 'minatojs22':
            session['user_id'] = 1
            session['username'] = 'Rikelme'
            session['is_admin'] = 1
            session['foto_perfil'] = 'default_profile.png'  # Foto padrão para o admin
            flash('Login realizado com sucesso!', 'success')
            return redirect(url_for('dashboard'))
        
        # Verificar outros usuários no banco de dados
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM usuarios_ WHERE username = %s", [username])
        user = cur.fetchone()
        cur.close()
        
        if user and user[3] == password:  # Índice 3 é a senha
            session['user_id'] = user[0]  # Índice 0 é o ID
            session['username'] = user[1]  # Índice 1 é o username
            session['is_admin'] = user[4]  # Índice 4 é o flag de admin
            session['foto_perfil'] = user[5] if len(user) > 5 and user[5] else 'default_profile.png'  # Foto de perfil
            flash('Login realizado com sucesso!', 'success')
            return redirect(url_for('dashboard'))
        else:
            error = 'Usuário ou senha inválidos'
            return render_template('login.html', error=error)
    
    return render_template('login.html')

# Rota para logout
@app.route('/logout')
def logout():
    session.clear()
    flash('Você saiu do sistema', 'info')
    return redirect(url_for('login'))

# Rota para o painel principal após login
@app.route('/dashboard')
@login_required
def dashboard():
    # Buscar dados para os gráficos
    cur = mysql.connection.cursor()
    
    # Total de associados em dia
    cur.execute("SELECT COUNT(*) FROM associados WHERE status_pagamento = 'em_dia' OR status_pagamento IS NULL")
    total_em_dia = cur.fetchone()[0]
    
    # Total de associados inadimplentes
    cur.execute("SELECT COUNT(*) FROM associados WHERE status_pagamento = 'inadimplente'")
    total_inadimplentes = cur.fetchone()[0]
    
    # Total geral de associados
    total_associados = total_em_dia + total_inadimplentes
    
    # Calcular porcentagens
    porcentagem_em_dia = round((total_em_dia / total_associados) * 100) if total_associados > 0 else 0
    porcentagem_inadimplentes = round((total_inadimplentes / total_associados) * 100) if total_associados > 0 else 0
    
    cur.close()
    
    return render_template('dashboard.html', 
                           total_em_dia=total_em_dia,
                           total_inadimplentes=total_inadimplentes,
                           porcentagem_em_dia=porcentagem_em_dia,
                           porcentagem_inadimplentes=porcentagem_inadimplentes)

# Rota para perfil do usuário
@app.route('/perfil', methods=['GET', 'POST'])
@login_required
def perfil():
    # Obter dados do usuário
    cur = mysql.connection.cursor()
    
    if session['username'] == 'Rikelme' and session['is_admin'] == 1:
        # Para o admin principal que não está no banco
        usuario = (1, 'Rikelme', 'Rikelme', 'minatojs22', 1, session.get('foto_perfil', 'default_profile.png'))
    else:
        cur.execute("SELECT * FROM usuarios_ WHERE id = %s", [session['user_id']])
        usuario = cur.fetchone()
    
    if request.method == 'POST':
        nome = request.form['nome']
        username = request.form['username']
        
        # Verificar se o nome de usuário já existe (se for diferente do atual)
        if username != usuario[1]:
            cur.execute("SELECT * FROM usuarios WHERE username = %s AND id != %s", [username, session['user_id']])
            existing_user = cur.fetchone()
            if existing_user:
                flash('Nome de usuário já existe!', 'danger')
                return redirect(url_for('perfil'))
        
        # Processar upload de foto, se houver
        if 'foto' in request.files and request.files['foto'].filename != '':
            foto = request.files['foto']
            if foto and allowed_file(foto.filename):
                # Criar nome de arquivo seguro com timestamp para evitar cache
                filename = secure_filename(foto.filename)
                nome_arquivo = f"{session['user_id']}_{int(datetime.now().timestamp())}_{filename}"
                foto.save(os.path.join(app.config['UPLOAD_FOLDER'], nome_arquivo))
                
                # Atualizar foto na sessão e no banco
                session['foto_perfil'] = nome_arquivo
                
                if session['username'] == 'Rikelme' and session['is_admin'] == 1:
                    # Para o admin principal, apenas atualizar a sessão
                    flash('Perfil atualizado com sucesso!', 'success')
                else:
                    # Atualizar no banco
                    cur.execute("UPDATE usuarios_ SET nome = %s, username = %s, foto_perfil = %s WHERE id = %s", 
                                (nome, username, nome_arquivo, session['user_id']))
                    mysql.connection.commit()
                    flash('Perfil atualizado com sucesso!', 'success')
            else:
                flash('Formato de arquivo não permitido. Use PNG, JPG, JPEG ou GIF.', 'danger')
                return redirect(url_for('perfil'))
        else:
            # Atualizar apenas nome e username
            if session['username'] == 'Rikelme' and session['is_admin'] == 1:
                # Para o admin principal, apenas atualizar a sessão
                session['username'] = username
                flash('Perfil atualizado com sucesso!', 'success')
            else:
                # Atualizar no banco
                cur.execute("UPDATE usuarios_ SET nome = %s, username = %s WHERE id = %s", 
                            (nome, username, session['user_id']))
                mysql.connection.commit()
                session['username'] = username
                flash('Perfil atualizado com sucesso!', 'success')
        
        cur.close()
        return redirect(url_for('perfil'))
    
    cur.close()
    return render_template('perfil.html', usuario=usuario)

# Rota para alteração de senha
@app.route('/alterar_senha', methods=['GET', 'POST'])
@login_required
def alterar_senha():
    if request.method == 'POST':
        senha_atual = request.form['senha_atual']
        nova_senha = request.form['nova_senha']
        confirmar_senha = request.form['confirmar_senha']
        
        # Verificar se as novas senhas coincidem
        if nova_senha != confirmar_senha:
            flash('As novas senhas não coincidem!', 'danger')
            return redirect(url_for('alterar_senha'))
        
        # Verificar a senha atual
        if session['username'] == 'Rikelme' and session['is_admin'] == 1:
            # Para o admin principal
            if senha_atual != 'minatojs22':
                flash('Senha atual incorreta!', 'danger')
                return redirect(url_for('alterar_senha'))
            
            # Aqui você poderia implementar a lógica para alterar a senha do admin principal
            # Como está hardcoded no código, você precisaria modificar o código fonte
            flash('Funcionalidade não disponível para o admin principal.', 'warning')
            return redirect(url_for('perfil'))
        else:
            # Para outros usuários
            cur = mysql.connection.cursor()
            cur.execute("SELECT senha FROM usuarios_ WHERE id = %s", [session['user_id']])
            user = cur.fetchone()
            
            if not user or user[0] != senha_atual:
                flash('Senha atual incorreta!', 'danger')
                cur.close()
                return redirect(url_for('alterar_senha'))
            
            # Atualizar a senha
            cur.execute("UPDATE usuarios_ SET senha = %s WHERE id = %s",    
                        (nova_senha, session['user_id']))
            mysql.connection.commit()
            cur.close()
            
            flash('Senha alterada com sucesso!', 'success')
            return redirect(url_for('perfil'))
    
    return render_template('alterar_senha.html')

# Modificar a rota de adicionar associado para incluir status de pagamento
@app.route('/add_associado', methods=['GET', 'POST'])
@login_required
def add_associado():
    if request.method == 'POST':
        nome = request.form['nome']
        cpf = request.form['cpf']
        endereco = request.form.get('endereco', '')
        modalidade = request.form['modalidade']
        status_pagamento = request.form.get('status_pagamento', 'em_dia')
        data_ultimo_pagamento = request.form.get('data_ultimo_pagamento', None)
        
        if not nome or not cpf or not modalidade:
            flash('Campos obrigatórios não podem estar vazios!', 'danger')
            return redirect('/add_associado')

        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO associados (nome, cpf, endereco, modalidade, status_pagamento, data_ultimo_pagamento) VALUES (%s, %s, %s, %s, %s, %s)", 
                    (nome, cpf, endereco, modalidade, status_pagamento, data_ultimo_pagamento))
        mysql.connection.commit()
        cur.close()
        flash('Associado cadastrado com sucesso!', 'success')
        return redirect('/associados')

    return render_template('add_associado.html')

# Rota para solicitar exclusão de associado
@app.route('/solicitar_exclusao/<int:associado_id>', methods=['GET', 'POST'])
@login_required
def solicitar_exclusao(associado_id):
    if request.method == 'POST':
        motivo = request.form['motivo']
        
        if not motivo:
            flash('É necessário informar um motivo para a exclusão', 'danger')
            return redirect(url_for('solicitar_exclusao', associado_id=associado_id))
        
        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO solicitacoes_exclusao (associado_id, usuario_id, motivo, status) VALUES (%s, %s, %s, 'pendente')", 
                    (associado_id, session['user_id'], motivo))
        mysql.connection.commit()
        cur.close()
        
        flash('Solicitação de exclusão enviada com sucesso!', 'success')
        return redirect(url_for('list_associados'))
    
    # Buscar dados do associado
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM associados WHERE id = %s", [associado_id])
    associado = cur.fetchone()
    cur.close()
    
    if not associado:
        flash('Associado não encontrado', 'danger')
        return redirect(url_for('list_associados'))
    
    return render_template('solicitar_exclusao.html', associado=associado)

# Rota para listar solicitações de exclusão (apenas admin)
@app.route('/solicitacoes_exclusao')
@admin_required
def listar_solicitacoes():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT se.id, a.nome, u.username, se.motivo, se.data_solicitacao, se.status 
        FROM solicitacoes_exclusao se
        JOIN associados a ON se.associado_id = a.id
        JOIN usuarios_ u ON se.usuario_id = u.id
        ORDER BY se.data_solicitacao DESC
    """)
    solicitacoes = cur.fetchall()
    cur.close()
    
    return render_template('solicitacoes_exclusao.html', solicitacoes=solicitacoes)

# Rota para aprovar/rejeitar solicitação de exclusão
@app.route('/processar_solicitacao/<int:solicitacao_id>/<acao>')
@admin_required
def processar_solicitacao(solicitacao_id, acao):
    if acao not in ['aprovar', 'rejeitar']:
        flash('Ação inválida', 'danger')
        return redirect(url_for('listar_solicitacoes'))
    
    cur = mysql.connection.cursor()
    
    if acao == 'aprovar':
        # Primeiro, obter o ID do associado
        cur.execute("SELECT associado_id FROM solicitacoes_exclusao WHERE id = %s", [solicitacao_id])
        result = cur.fetchone()
        
        if result:
            associado_id = result[0]
            # Excluir o associado
            cur.execute("DELETE FROM associados WHERE id = %s", [associado_id])
            # Atualizar status da solicitação
            cur.execute("UPDATE solicitacoes_exclusao SET status = 'aprovada' WHERE id = %s", [solicitacao_id])
            mysql.connection.commit()
            flash('Solicitação aprovada e associado excluído com sucesso', 'success')
        else:
            flash('Solicitação não encontrada', 'danger')
    else:  # rejeitar
        cur.execute("UPDATE solicitacoes_exclusao SET status = 'rejeitada' WHERE id = %s", [solicitacao_id])
        mysql.connection.commit()
        flash('Solicitação rejeitada', 'info')
    
    cur.close()
    return redirect(url_for('listar_solicitacoes'))

# Rota para gerenciar usuários (apenas admin)
@app.route('/usuarios_')
@admin_required
def listar_usuarios():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM usuarios_ ORDER BY username")
    usuarios = cur.fetchall()
    cur.close()
    
    return render_template('usuarios.html', usuarios=usuarios)

# Rota para adicionar usuário (apenas admin)
@app.route('/add_usuario', methods=['GET', 'POST'])
@admin_required
def add_usuario():
    if request.method == 'POST':
        username = request.form['username']
        nome = request.form['nome']
        password = request.form['password']
        is_admin = 1 if request.form.get('is_admin') else 0
        
        if not username or not nome or not password:
            flash('Campos obrigatórios não podem estar vazios!', 'danger')
            return redirect(url_for('add_usuario'))
        
        # Verificar se o usuário já existe
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM usuarios_ WHERE username = %s", [username])
        existing_user = cur.fetchone()
        
        if existing_user:
            flash('Nome de usuário já existe!', 'danger')
            return redirect(url_for('add_usuario'))
        
        # Inserir novo usuário
        cur.execute("INSERT INTO usuarios_ (username, nome, senha, is_admin) VALUES (%s, %s, %s, %s)", 
                    (username, nome, password, is_admin))
        mysql.connection.commit()
        cur.close()
        
        flash('Usuário cadastrado com sucesso!', 'success')
        return redirect(url_for('listar_usuarios'))
    
    return render_template('add_usuario.html')

# Rota para listar associados
@app.route('/associados')
@login_required
def list_associados():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM associados ORDER BY nome")
    associados = cur.fetchall()
    cur.close()
    
    return render_template('list_associados.html', associados=associados)

# Rota para excluir usuário (apenas admin)
@app.route('/excluir_usuario/<int:usuario_id>')
@admin_required
def excluir_usuario(usuario_id):
    # Não permitir excluir o próprio usuário logado
    if usuario_id == session.get('user_id'):
        flash('Você não pode excluir seu próprio usuário', 'danger')
        return redirect(url_for('listar_usuarios'))
    
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM usuarios_ WHERE id = %s", [usuario_id])
    mysql.connection.commit()
    cur.close()
    
    flash('Usuário excluído com sucesso', 'success')
    return redirect(url_for('listar_usuarios'))

# Rota para servir o logo
@app.route('/logo_sindicato.png')
def serve_logo():
    return send_from_directory(app.root_path, 'logo_sindicato.png')

if __name__ == '__main__':
    app.run(debug=True)
