# Plano — Meu Assessor e Pastor One 24 horas na nuvem (Brasil)

Pedido do pastor (27/10/2026): o assessor e o app funcionando o tempo todo, com o PC desligado, e o Pastor One
abrindo no celular de qualquer lugar. **Só o plano**: nada é contratado nem mudado sem a aprovação do pastor.
Muda a decisão anterior "só neste PC" (etapa I do plano do Pastor One).

---

## 1. O que muda para o pastor

| Hoje (no PC) | Na nuvem |
|---|---|
| Para quando o PC desliga ou dorme | Funciona 24 horas |
| Resumo da manhã às vezes atrasa (PC acorda tarde) | Sai na hora certa todo dia |
| App só abre neste PC | App abre no celular, de qualquer lugar, com cadeado (HTTPS) e instalável (PWA) |
| Cópia do banco na pasta do PC | Cópia diária fora do servidor (e uma no PC) |

O WhatsApp, os comandos, a IA e os dados continuam **os mesmos**: é o mesmo sistema, em outro computador.

## 2. Onde

- **Um servidor virtual no Brasil (São Paulo)**, por causa da LGPD e da velocidade. Opções conhecidas: AWS
  (Lightsail/EC2, região São Paulo), Google Cloud (southamerica-east1), Azure (Brazil South), Oracle Cloud
  (São Paulo) e Magalu Cloud (brasileira, cobra em reais).
- **Tamanho:** 2 processadores, 4 GB de memória, 60–80 GB de disco. Roda tudo o que já roda no PC.
- **Custo estimado:** US$ 20 a 40 por mês pelo servidor (a confirmar na página de preços do provedor escolhido),
  mais um domínio próprio (ex.: `pastorone.com.br`, em torno de R$ 40 por ano) e alguns centavos de armazenamento
  das cópias. A IA continua cobrada à parte, como hoje.
- **Recomendação:** um provedor grande com região em São Paulo e painel simples (ex.: AWS Lightsail), ou a Magalu
  Cloud se o pastor preferir pagar em reais. A escolha é do pastor.

## 3. Segurança (antes de ligar, não depois)

1. **Só uma porta aberta para a internet: a 443 (HTTPS)**, por um "porteiro" (Caddy) que faz o cadeado sozinho.
   Banco de dados, Evolution (WhatsApp), n8n e Redis ficam **fechados** na rede interna do servidor.
2. **Acesso de manutenção (SSH) só com chave**, nunca com senha, e só a partir de endereços autorizados.
3. **Login do app como hoje**: senha + código de 6 dígitos, bloqueio após erros, sessão curta, dado 🔒 com código
   reconfirmado. O webhook do WhatsApp continua exigindo o token.
4. **Segredos só no `.env` do servidor**, com permissão apenas do sistema; o pastor coloca as chaves (OpenAI,
   Anthropic, Google) — eu não vejo nem digito.
5. **Cópias de segurança**: diária, criptografada, guardada **fora** do servidor (armazenamento de outro serviço) e
   uma cópia baixada para o PC; teste de restauração antes de ligar de vez.
6. **Atualizações de segurança automáticas** do sistema e alerta se o assessor parar (o pastor recebe aviso).
7. **LGPD**: dados no Brasil, acesso só do pastor, registro de quem acessou dado 🔒 (já existe), nada de dado de
   membro em logs.

## 4. Como migrar sem parar o assessor

1. **Pastor**: cria a conta no provedor e o servidor (eu guio passo a passo); registra o domínio.
2. **Eu**: preparo a versão "servidor" do `docker-compose` (Caddy + portas fechadas + cópias criptografadas) e um
   roteiro de instalação; testes no PC antes.
3. **Instalação no servidor** e restauração de uma cópia do banco de hoje.
4. **Período em paralelo** (alguns dias): o PC continua respondendo o WhatsApp; no servidor confiro o app, o banco e
   as rotinas com os dados reais.
5. **Virada**: o pastor reconecta o WhatsApp no servidor (lê o QR Code) e refaz a ligação da Google Agenda e da
   Microsoft (o endereço de retorno muda para o domínio). O PC passa a ser só reserva.
6. **Volta atrás, se precisar**: o PC continua pronto para assumir com a última cópia.

## 5. Preparar para vários pastores (depois)

O servidor já nasce pensando no produto (ver `docs/PRINCIPIOS.md` §4): identidade do distrito na configuração,
dados separados por distrito, custo da IA por pastor. Para o primeiro cliente entram LGPD/contrato e auditoria de
segurança externa (etapa K).

## 6. Decisões

- **Provedor (recomendado ao pastor, 27/10/2026): AWS, região São Paulo** — começa num servidor Lightsail (preço
  fixo) e cresce dentro da AWS (servidores maiores, banco gerenciado, cópias no S3) quando houver outros pastores.
- **Domínio — escolhido pelo pastor (27/10/2026): `pastorone.com.br`** (no nome do pastor; registro no registro.br). `meuassessor.com.br` já tem dono; também livres: `pastorone.com.br` (marca do
  produto; app em `app.pastorone.com.br`), `meuassessorpastoral.com.br`, `assessorpastoral.com.br`,
  `meuassessor.dev.br`. O pastor registra no registro.br.
- **Titularidade**: tudo começa no nome do pastor e depois passa para o **CPF da esposa**, que fará a venda (CNPJ
  só se for preciso). Ao transferir, trocar o titular de: domínio (registro.br), conta AWS, contas de IA
  (Anthropic, OpenAI), repositório no GitHub; e configurar a marca dela no sistema.
- **Quando**: depois do teste do cérebro novo com a chave e de algumas semanas estáveis no PC.
