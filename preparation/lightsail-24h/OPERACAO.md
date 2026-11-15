# Organização operacional

## Atualização de integração — 07/11/2026

Estado atual: NÃO APTO PARA PRODUÇÃO. Esta atualização prevalece sobre conclusões
anteriores de ausência de bloqueios; o restante do texto é preservado como histórico.
O contexto, branch dev/python-3.14.10 e hook foram validados em sessão temporária
pelo executor oficial. Nenhum Guardião, hook ou Compose de desenvolvimento foi editado.
Detalhes atuais: [INTEGRACAO-20261107.md](INTEGRACAO-20261107.md).

## Registro anterior preservado

Fonte central: Meu Assessor.
Interface de gestão: Pastor One.
Canal de comunicação: WhatsApp.

## Regras
- Um backend principal.
- Um banco principal.
- Uma instância ativa do agendador.
- Uma instância ativa do WhatsApp.
- Nenhuma alteração silenciosa no banco.
- Nenhum dado sensível nos logs.
- Toda escrita autenticada, autorizada e auditada.
- Dados restritos exigem confirmação adicional.
- Sem fallback para dados demonstrativos em produção.
- Falhas de conectividade devem aparecer como indisponibilidade.

## Separação
Desenvolvimento: MacBook.
Produção: servidor Linux.
Frontend: Cloudflare Workers.
Backups: armazenamento externo protegido.

## Verificações antes da liberação
- Identidade do usuário vinculada entre sistemas.
- Permissões por operação e igreja.
- TLS e serviço privado.
- Backups e restauração comprovados.
- Testes de carga, segurança e recuperação.
- Ausência de alterações indevidas no Git.
