# 🏥 SIS — Sistema Integrado de Saúde
## Gerenciamento de Visitas

### Estrutura do projeto
```
sis/
├── app.py              ← Backend Flask + lógica de negócio
├── sis.db              ← Banco SQLite (criado automaticamente)
├── requirements.txt
├── templates/
│   └── index.html      ← Frontend (Jinja2 + JS)
└── static/
    ├── style.css
    ├── whatsapp.png
    └── instagram.png
```

### Instalação e execução

```bash
# 1. Instale o Flask (único requisito)
pip install flask

# 2. Entre na pasta do projeto
cd sis

# 3. Rode o servidor
python app.py

# 4. Acesse no navegador
http://localhost:5000
```

O banco `sis.db` é criado automaticamente com dados de exemplo na primeira execução.

---

### Funcionalidades

| Função | Como usar |
|---|---|
| **Calendário de slots** | Navega semanas com ◂ ▸; slots verdes = livres, vermelhos = ocupados |
| **Agendar clicando no slot** | Clique numa bolinha verde → preencha visitante + paciente → Solicitar |
| **🔍 Pesquisar usuário** | Busca pacientes ou visitantes por nome/CPF; clicar num paciente filtra toda a tela |
| **⏳ Filtrar** | Filtra solicitações por data, horário e status |
| **✅ Aceitar** | Aprova o pedido → slot fica vermelho automaticamente |
| **✗ Recusar** | Rejeita o pedido (slot permanece verde) |
| **🚫 Restringir** | Bloqueia o visitante; impede novos agendamentos deste CPF |

### API REST disponível

| Método | Rota | Descrição |
|---|---|---|
| GET | `/` | Página principal |
| GET | `/api/slots_semana?data_inicio=YYYY-MM-DD` | Slots da semana |
| GET | `/api/pedidos?status=&data=&hora=&q=` | Listar pedidos com filtros |
| GET | `/api/pesquisar?q=&tipo=paciente\|visitante` | Pesquisa |
| POST | `/solicitar_agendamento` | Criar pedido `{visitor_name, visitor_cpf, patient_name, slot_id}` |
| POST | `/confirmar_agendamento/<id>` | Aceitar pedido |
| POST | `/recusar_agendamento/<id>` | Recusar pedido |
| POST | `/restringir_visitante` | Restringir/liberar visitante `{cpf, nome, acao}` |
