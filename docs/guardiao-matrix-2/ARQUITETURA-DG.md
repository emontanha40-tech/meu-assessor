# D–G — arquitetura de laboratório, sem ativação operacional

## Reutilização e autoridade

O executor `scripts/ma.py` permanece a autoridade central, sem alteração nesta
missão. A/B fornecem catálogo, diagnóstico e memória consultivos; C fornece a
sessão copy-on-write; C.1 continua admitindo somente sua fonte fixa; C.2 fornece
armazenamento atômico, descritores seguros, locks e validação de protocolo.
Nenhum código anterior foi substituído e nenhuma regra permanente foi ampliada.

Os novos módulos são consumidores adicionais das verificações/admissões existentes,
sem ação CLI própria. A assinatura D é uma condição adicional à admissão oficial,
não uma autoridade paralela. Todos os contratos novos são exclusivamente sintéticos.
Não existe rota que aceite contrato de usuário para executar sobre fontes reais.

## D — assinatura e consumo

`autoridade_sintetica.py` verifica Ed25519 usando `cryptography==50.0.2`, dependência
já instalada. A implementação contém somente operações com chaves públicas. Não
gera nem armazena chaves privadas. Os testes mantêm o emissor descartável em outro
processo local e enviam ao verificador apenas chave pública e assinatura.
Esse emissor fictício não representa a identidade do proprietário.

Um cadastro público explícito em memória associa SHA-256 da chave pública aos seus
32 bytes. Não importa chaves de documentos, prompts, arquivos do projeto ou saídas
externas. Não existe cadastro operacional ou identidade real ativada.

O contrato usa dataclass fechada, tipos estritos e JSON canônico com separador de
domínio. Vincula identificador aleatório, chave, projeto fictício, ambiente testes,
sessão, categoria, operação, arquivos exatos, referência física do projeto, hash da
fixture, emissão, expiração, usos, versão, política e limites. A verificação exige
assinatura, contexto oficial, política superior, prazo de até 120 segundos e cota
de até duas utilizações. Mesmo uma assinatura válida não libera deploy, produção,
credenciais, caminhos externos, categorias desconhecidas ou aumento de limites.

`JournalAutoridade` estende o protocolo do backend C.2 em raiz sintética própria,
sem alterar o protocolo anterior. Registra consumo, revogação, resultado e
interrupção, com escopo técnico, referências e hashes. Toda transação relê e valida
o estado sob flock não bloqueante, faz gravação completa/fsync/replace/fsync e
confere identidade antes da publicação. Não há retry após lock ocupado ou recusa.
O consumo é registrado antes da correção; falha posterior não devolve a cota.

O journal vazio inicial é materializado; a ausência posterior do arquivo é uma
recusa, inclusive na reabertura. Rollback observado pela instância é recusado.
ID de autorização não pode ser reutilizado com outro contrato; ID de operação
não pode ser reciclado para novo consumo. Finalização verifica o vínculo exato
com sua reserva, inclusive se duas utilizações terminarem fora de ordem.
Recuperação encerra reservas incompletas sem executar correções ou devolver uso.
A revogação é apenas uma API de simulação com contrato assinado; não é um serviço
de revogação do proprietário.

## F — correção delimitada

`autocorrecao_assinada.py` executa compreender/classificar, conferir assinatura e
escopo, planejar, consumir, corrigir cópia, testar, registrar e reverter. Cada
correção recebe uma nova sessão C admitida pelo executor. Categorias existentes
reutilizadas: documentação, formatação, diagnóstico fictício, relatório próprio e
organização de artefato fictício. Reconhecimento de recorrência é determinístico,
por fixture/categoria conhecida, sem inferência sobre logs privados.

Há comparação exata com a transformação existente, identidade/hash da fonte,
limites e diff não vazio. Markdown/texto preservam tokens. JSON preserva o objeto,
exceto a substituição literal de diagnóstico fictício já fixada na Etapa C.
Não são aceitas instruções de reescrita livre ou alteração de regras de segurança.

O journal de autoridade registra reserva e resultado em todas as categorias.
Documentação também usa o protocolo granular original C.2, com cinco estados.
As demais categorias mantêm o protocolo C.2 intacto: não são falsamente registradas
como `documentacao/manual.md`; o relatório técnico identifica seu arquivo fechado
e hashes e o ledger o vincula pelo contrato. Artefatos são retidos, sem exclusão.

## G — segregação fictícia

`projetos_sinteticos.py` cria exatamente três cadastros: sintetico-a/b/c, em
diretórios temporários próprios com nomes semelhantes. As fixtures possuem
diretório `.git` e HEAD fictícios; **não são repositórios inicializados com Git**.
A identidade de repositório é estrutural, por dispositivo/inode de raiz e `.git`.
Não houve comando Git direto nem acesso a repositórios reais externos.

Cadastro externo, objeto copiado, raiz simbólica, identidade substituída, ambiente
divergente, caminho fora da lista, arquivo com symlink ou múltiplos hardlinks são
recusados. Políticas têm identificadores independentes e participam da referência
assinada. `JornaisSeparados` cria três raízes físicas distintas por admissões C
oficiais. Memória técnica é segregada por projeto em memória, não persistida como
autorização. Assinatura para A não passa em B/C, mesmo usando a mesma chave pública.

O plano de controle valida os projetos fictícios; as correções F ocorrem em cópias
sintéticas separadas, nunca nas fontes desses projetos ou nos projetos operacionais.
Meu Assessor real continua sujeito exclusivamente ao cadastro e à branch atuais
do executor. Pastor One e Studio Visual Pro reais não foram acessados ou cadastrados.

## Orquestração

`inteligencia/missao.py` reutiliza interpretação de códigos e consulta condicionada
da memória anterior. Expõe dependências D/E/F/G, continuidade independente do E05,
recusa de retry e `autoriza_execucao=False`. Não possui I/O, emissão de autoridade
ou alteração de contratos. Journals existentes registram os resultados permitidos.
Não foi criado outro executor.

## Limites de evidência

- Concorrência foi exercitada com processos locais reais, lock cooperativo e
  arquivos fictícios. Não é prova contra processo hostil do mesmo usuário.
- Cadeia de hashes não impede reconstrução deliberada ou restauração de snapshot
  antigo antes de uma nova instância. Ainda falta âncora independente durável.
- Falhas de gravação e interrupções foram simuladas; não houve corte de energia,
  SIGKILL de operação real, reboot ou homologação de armazenamento pós-reboot.
- Bloqueio de rede dos testes é feito em Python; não é homologação de kernel,
  sockets, containers ou sandbox macOS. O E05 real continua pendente.
- O relógio e o cadastro público do laboratório não são serviços confiáveis do
  proprietário. Não há gestão operacional de rotação de chave ou revogação.
- Diretórios temporários podem desaparecer; não são um armazenamento operacional
  homologado. Chaves privadas de teste nunca são gravadas neles.
- Código Python e hooks não impedem comandos diretos ou outras aplicações.

Próxima ativação exige aprovar autoridade emissora independente, cadastro público
protegido, âncora contra rollback/reprodução e integração revisada com o núcleo.
Nenhum destes itens está ativado por esta missão. O patch de seletor de testes
anexo é somente proposta, para evitar regressões completas durante iteração futura;
não altera permissões enquanto não for aprovado e aplicado.
