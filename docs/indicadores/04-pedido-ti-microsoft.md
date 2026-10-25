# Pedido à TI — aprovação do aplicativo "Meu Assessor" (leitura de e-mail)

Texto pronto para enviar à TI da Associação/União (Microsoft 365 da Adventistas).

---

**Assunto:** Aprovação de aplicativo (Mail.Read) para o pastor Eduardo Montanha — distrito Cornélio Procópio

Olá, equipe de TI.

Sou o pastor Eduardo Montanha de Mello (eduardo.montanha@adventistas.org), do distrito de Cornélio Procópio (ANP).

Uso um assistente pessoal ("Meu Assessor") para acompanhar os indicadores do distrito. Assinei no Power BI os
relatórios **Boletim Estratégico (C1S1)** e **Boletim Integrados na Missão**, com envio "após a atualização dos dados".
Esses e-mails chegam na minha caixa institucional. Quero que o assistente leia **somente esses e-mails** para guardar
o histórico mensal dos indicadores e me avisar quando forem atualizados.

Ao autorizar, a Microsoft informou que o aplicativo precisa de **aprovação do administrador**. Peço, por favor, a
avaliação e, se possível, a aprovação:

| Item | Valor |
|---|---|
| Nome do aplicativo | Meu Assessor |
| ID do aplicativo (cliente) | 0163214d-d350-4931-8ac4-d0d93404aeb2 |
| Registrado em | diretório pessoal do pastor (ec121490-3f2c-4432-bf13-25ee8e27320c) |
| Tipo | cliente público, sem segredo, roda no meu computador |
| Permissões (todas **delegadas**, nenhuma de aplicativo) | `Mail.Read`, `User.Read`, `offline_access` |
| Caixa acessada | apenas a minha, e só enquanto eu estiver com a autorização ativa |
| O que é lido | só os e-mails das assinaturas do Power BI ("Subscription for Boletim…") |

Para limitar ao máximo, a TI pode:
- marcar o aplicativo com **"Atribuição necessária"** e atribuir **somente ao meu usuário**; e/ou
- aprovar apenas `Mail.Read` e `User.Read`.

Link de aprovação do administrador (para o locatário Adventistas):

```
https://login.microsoftonline.com/01ee7ae0-42ba-41a5-bb7b-8d4af8db7f07/v2.0/adminconsent?client_id=0163214d-d350-4931-8ac4-d0d93404aeb2&scope=https://graph.microsoft.com/Mail.Read%20https://graph.microsoft.com/User.Read&redirect_uri=http://127.0.0.1:8000/microsoft/retorno
```

**Alternativa, se preferirem não aprovar o aplicativo:** liberar o encaminhamento automático **somente** dos e-mails
de assinatura do Power BI da minha caixa para o meu e-mail pessoal (hoje a regra é recusada com "Permissões
insuficientes").

Posso revogar o acesso a qualquer momento, e fico à disposição para qualquer ajuste.

Obrigado,
Pr. Eduardo Montanha de Mello
Distrito de Cornélio Procópio — ANP
