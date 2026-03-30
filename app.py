"""
SIS - Sistema Integrado de Saúde
Backend Flask + SQLite para gerenciamento de visitas
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for
import sqlite3
import os
from datetime import date, timedelta

app = Flask(__name__)
DB = os.path.join(os.path.dirname(__file__), 'sis.db')

# ─────────────────────────────────────────────
#  BANCO DE DADOS
# ─────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    # Tabela de pacientes
    c.execute('''
        CREATE TABLE IF NOT EXISTS pacientes (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            nome     TEXT    NOT NULL,
            cpf      TEXT    UNIQUE NOT NULL,
            email    TEXT,
            contato  TEXT,
            restrito INTEGER DEFAULT 0
        )
    ''')

    # Tabela de visitantes
    c.execute('''
        CREATE TABLE IF NOT EXISTS visitantes (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            nome     TEXT    NOT NULL,
            cpf      TEXT    UNIQUE NOT NULL,
            email    TEXT,
            contato  TEXT,
            restrito INTEGER DEFAULT 0
        )
    ''')

    # Tabela de slots de horário
    c.execute('''
        CREATE TABLE IF NOT EXISTS slots (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            data        TEXT NOT NULL,          -- YYYY-MM-DD
            day_of_week TEXT NOT NULL,          -- SEG, TER …
            time        TEXT NOT NULL,          -- HH:MM
            is_booked   INTEGER DEFAULT 0,
            UNIQUE(data, time)
        )
    ''')

    # Tabela de pedidos de visita
    c.execute('''
        CREATE TABLE IF NOT EXISTS pedidos (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            visitor_name TEXT NOT NULL,
            visitor_cpf  TEXT NOT NULL,
            patient_name TEXT NOT NULL,
            slot_id      INTEGER NOT NULL REFERENCES slots(id),
            status       TEXT DEFAULT 'Pendente',   -- Pendente | Confirmado | Recusado
            criado_em    TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    conn.commit()

    # ── Seed de dados de exemplo ──────────────────────────────
    # Pacientes
    pacientes_seed = [
        ('Maria José',   '111.111.111-11', 'mariajose@email.com',  '82 9000-0001'),
        ('João Silva',   '222.222.222-22', 'joaosilva@email.com',   '82 9000-0002'),
        ('Ana Pereira',  '333.333.333-33', 'anapereira@email.com',  '82 9000-0003'),
    ]
    for p in pacientes_seed:
        c.execute('INSERT OR IGNORE INTO pacientes (nome,cpf,email,contato) VALUES (?,?,?,?)', p)

    # Visitantes
    visitantes_seed = [
        ('Ana José',     '444.444.444-44', 'anajose@email.com',    '82 9000-0010'),
        ('Carlos Souza', '555.555.555-55', 'carlos@email.com',     '82 9000-0011'),
        ('Beatriz Lima', '666.666.666-66', 'beatriz@email.com',    '82 9000-0012'),
    ]
    for v in visitantes_seed:
        c.execute('INSERT OR IGNORE INTO visitantes (nome,cpf,email,contato) VALUES (?,?,?,?)', v)

    # Gera slots para a semana corrente
    _seed_slots_semana(c)

    # Pedido de exemplo
    c.execute("INSERT OR IGNORE INTO pedidos (id,visitor_name,visitor_cpf,patient_name,slot_id,status) VALUES (1,'Ana José','444.444.444-44','Maria José',1,'Pendente')")

    conn.commit()
    conn.close()
    print("✅  Banco de dados iniciado:", DB)


def _seed_slots_semana(cursor):
    """Cria slots para a semana corrente (SEG–DOM) nos horários 16:00, 16:30, 17:00."""
    nomes_dia = ['SEG','TER','QUA','QUI','SEX','SAB','DOM']
    horarios  = ['16:00', '16:30', '17:00', '17:30', '18:00']

    hoje  = date.today()
    # Segunda-feira da semana atual
    seg   = hoje - timedelta(days=hoje.weekday())

    for i in range(7):
        dia  = seg + timedelta(days=i)
        nome = nomes_dia[i]
        for h in horarios:
            cursor.execute(
                'INSERT OR IGNORE INTO slots (data, day_of_week, time) VALUES (?,?,?)',
                (dia.isoformat(), nome, h)
            )


def _gerar_slots_se_necessario():
    """Garante que existem slots para a semana actual sempre que o app arranca."""
    conn = get_db()
    c    = conn.cursor()
    _seed_slots_semana(c)
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
#  ROTAS PRINCIPAIS
# ─────────────────────────────────────────────

@app.route('/')
def index():
    """Página principal – carrega slots e pedidos."""
    conn    = get_db()
    paciente_id = request.args.get('paciente_id', 1, type=int)
    filtro_data = request.args.get('data', '')
    filtro_hora = request.args.get('hora', '')
    filtro_status = request.args.get('status', '')
    busca   = request.args.get('q', '').strip()

    # Paciente seleccionado para a barra superior
    paciente = conn.execute(
        'SELECT * FROM pacientes WHERE id=?', (paciente_id,)
    ).fetchone()

    # Lista de todos os pacientes (para pesquisa / dropdown)
    pacientes = conn.execute('SELECT * FROM pacientes').fetchall()

    # Slots da semana corrente
    hoje = date.today()
    seg  = hoje - timedelta(days=hoje.weekday())
    dom  = seg + timedelta(days=6)
    slots_rows = conn.execute(
        'SELECT * FROM slots WHERE data BETWEEN ? AND ? ORDER BY time, data',
        (seg.isoformat(), dom.isoformat())
    ).fetchall()
    slots = [dict(s) for s in slots_rows]

    # Query de pedidos com filtros opcionais
    sql    = '''SELECT p.*, s.day_of_week, s.time, s.data as slot_data, s.is_booked
                FROM pedidos p JOIN slots s ON p.slot_id = s.id WHERE 1=1'''
    params = []

    if filtro_data:
        sql += ' AND s.data = ?';   params.append(filtro_data)
    if filtro_hora:
        sql += ' AND s.time = ?';   params.append(filtro_hora)
    if filtro_status:
        sql += ' AND p.status = ?'; params.append(filtro_status)
    if busca:
        sql += ' AND (p.visitor_name LIKE ? OR p.visitor_cpf LIKE ? OR p.patient_name LIKE ?)'
        params += [f'%{busca}%', f'%{busca}%', f'%{busca}%']

    sql += ' ORDER BY p.criado_em DESC'
    pedidos_rows = conn.execute(sql, params).fetchall()

    # Transforma em dicts com sub-objecto slot (para o template Jinja)
    pedidos = []
    for row in pedidos_rows:
        d = dict(row)
        d['slot'] = {
            'id':          d['slot_id'],
            'day_of_week': d['day_of_week'],
            'time':        d['time'],
            'data':        d['slot_data'],
            'is_booked':   d['is_booked'],
        }
        pedidos.append(d)

    conn.close()
    return render_template(
        'index.html',
        slots=slots,
        pedidos=pedidos,
        paciente=paciente,
        pacientes=pacientes,
        filtro_data=filtro_data,
        filtro_hora=filtro_hora,
        filtro_status=filtro_status,
        busca=busca,
    )


# ─────────────────────────────────────────────
#  API – AGENDAMENTOS
# ─────────────────────────────────────────────

@app.route('/solicitar_agendamento', methods=['POST'])
def solicitar_agendamento():
    """Cria um novo pedido de visita (chamado pelo JS do frontend)."""
    data = request.get_json(force=True)
    visitor_name = data.get('visitor_name', '').strip()
    visitor_cpf  = data.get('visitor_cpf',  '').strip()
    patient_name = data.get('patient_name', '').strip()
    slot_id      = data.get('slot_id')

    if not all([visitor_name, visitor_cpf, patient_name, slot_id]):
        return jsonify({'ok': False, 'message': 'Dados incompletos.'}), 400

    conn = get_db()

    # Verifica se o visitante está restrito
    visitante = conn.execute(
        'SELECT restrito FROM visitantes WHERE cpf=?', (visitor_cpf,)
    ).fetchone()
    if visitante and visitante['restrito']:
        conn.close()
        return jsonify({'ok': False, 'message': 'Visitante restrito. Não é possível agendar.'}), 403

    # Verifica se o slot existe e está livre
    slot = conn.execute('SELECT * FROM slots WHERE id=?', (slot_id,)).fetchone()
    if not slot:
        conn.close()
        return jsonify({'ok': False, 'message': 'Slot inválido.'}), 404
    if slot['is_booked']:
        conn.close()
        return jsonify({'ok': False, 'message': 'Horário já ocupado.'}), 409

    # Verifica pedido duplicado pendente
    duplicado = conn.execute(
        "SELECT id FROM pedidos WHERE slot_id=? AND status='Pendente'", (slot_id,)
    ).fetchone()
    if duplicado:
        conn.close()
        return jsonify({'ok': False, 'message': 'Já existe um pedido pendente para este horário.'}), 409

    conn.execute(
        'INSERT INTO pedidos (visitor_name, visitor_cpf, patient_name, slot_id) VALUES (?,?,?,?)',
        (visitor_name, visitor_cpf, patient_name, slot_id)
    )
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'message': f'Pedido de visita criado com sucesso para {visitor_name}!'})


@app.route('/confirmar_agendamento/<int:pedido_id>', methods=['POST'])
def confirmar_agendamento(pedido_id):
    """Aceita um pedido e marca o slot como ocupado (bolinha fica vermelha)."""
    conn = get_db()
    pedido = conn.execute('SELECT * FROM pedidos WHERE id=?', (pedido_id,)).fetchone()
    if not pedido:
        conn.close()
        return jsonify({'ok': False, 'message': 'Pedido não encontrado.'}), 404
    if pedido['status'] != 'Pendente':
        conn.close()
        return jsonify({'ok': False, 'message': f'Pedido já está {pedido["status"]}.'}), 409

    # Marca pedido como Confirmado
    conn.execute("UPDATE pedidos SET status='Confirmado' WHERE id=?", (pedido_id,))
    # Marca slot como ocupado → bolinha fica VERMELHA
    conn.execute("UPDATE slots SET is_booked=1 WHERE id=?", (pedido['slot_id'],))
    # Recusa automaticamente outros pedidos pendentes para o mesmo slot
    conn.execute(
        "UPDATE pedidos SET status='Recusado' WHERE slot_id=? AND id!=? AND status='Pendente'",
        (pedido['slot_id'], pedido_id)
    )
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'message': 'Agendamento confirmado! O horário está agora ocupado.'})


@app.route('/recusar_agendamento/<int:pedido_id>', methods=['POST'])
def recusar_agendamento(pedido_id):
    conn = get_db()
    pedido = conn.execute('SELECT * FROM pedidos WHERE id=?', (pedido_id,)).fetchone()
    if not pedido:
        conn.close()
        return jsonify({'ok': False, 'message': 'Pedido não encontrado.'}), 404

    conn.execute("UPDATE pedidos SET status='Recusado' WHERE id=?", (pedido_id,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'message': 'Pedido recusado.'})


@app.route('/restringir_visitante', methods=['POST'])
def restringir_visitante():
    """Restringe um visitante pelo CPF."""
    data = request.get_json(force=True)
    cpf  = data.get('cpf', '').strip()
    acao = data.get('acao', 'restringir')   # 'restringir' ou 'liberar'

    if not cpf:
        return jsonify({'ok': False, 'message': 'CPF obrigatório.'}), 400

    valor = 1 if acao == 'restringir' else 0
    conn  = get_db()

    # Insere visitante se não existir ainda (registro automático)
    nome = data.get('nome', 'Desconhecido')
    conn.execute(
        'INSERT OR IGNORE INTO visitantes (nome, cpf) VALUES (?,?)', (nome, cpf)
    )
    conn.execute('UPDATE visitantes SET restrito=? WHERE cpf=?', (valor, cpf))
    conn.commit()
    conn.close()

    msg = f'Visitante {cpf} {"restrito" if valor else "liberado"} com sucesso.'
    return jsonify({'ok': True, 'message': msg})


# ─────────────────────────────────────────────
#  API – PESQUISA E FILTROS
# ─────────────────────────────────────────────

@app.route('/api/pesquisar')
def api_pesquisar():
    """Pesquisa pacientes e visitantes pelo nome ou CPF."""
    q    = request.args.get('q', '').strip()
    tipo = request.args.get('tipo', 'paciente')   # 'paciente' | 'visitante'

    tabela = 'pacientes' if tipo == 'paciente' else 'visitantes'
    conn   = get_db()
    rows   = conn.execute(
        f'SELECT * FROM {tabela} WHERE nome LIKE ? OR cpf LIKE ? ORDER BY nome',
        (f'%{q}%', f'%{q}%')
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/slots_semana')
def api_slots_semana():
    """Devolve os slots da semana corrente (ou de uma data específica)."""
    data_str = request.args.get('data_inicio', '')
    try:
        inicio = date.fromisoformat(data_str) if data_str else date.today()
        # Recua para segunda-feira
        inicio = inicio - timedelta(days=inicio.weekday())
    except ValueError:
        inicio = date.today() - timedelta(days=date.today().weekday())

    fim  = inicio + timedelta(days=6)
    conn = get_db()
    rows = conn.execute(
        'SELECT * FROM slots WHERE data BETWEEN ? AND ? ORDER BY time, data',
        (inicio.isoformat(), fim.isoformat())
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/pedidos')
def api_pedidos():
    """Lista pedidos com filtros opcionais: status, data, hora, q."""
    status = request.args.get('status', '')
    data   = request.args.get('data',   '')
    hora   = request.args.get('hora',   '')
    q      = request.args.get('q',      '').strip()

    sql    = '''SELECT p.*, s.day_of_week, s.time, s.data as slot_data
                FROM pedidos p JOIN slots s ON p.slot_id = s.id WHERE 1=1'''
    params = []
    if status: sql += ' AND p.status=?';                   params.append(status)
    if data:   sql += ' AND s.data=?';                     params.append(data)
    if hora:   sql += ' AND s.time=?';                     params.append(hora)
    if q:
        sql += ' AND (p.visitor_name LIKE ? OR p.visitor_cpf LIKE ?)'
        params += [f'%{q}%', f'%{q}%']
    sql += ' ORDER BY p.criado_em DESC'

    conn = get_db()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# ─────────────────────────────────────────────
#  ARRANQUE
# ─────────────────────────────────────────────

if __name__ == '__main__':
    init_db()
    _gerar_slots_se_necessario()
    print("🚀  Servidor a correr em http://localhost:5000")
    app.run(debug=True, port=5000)