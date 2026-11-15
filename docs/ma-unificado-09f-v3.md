# MA-UNIFICADO-09F — daemon Docker descartável: inviável sem ampliar escopo

13/11/2026. Checkpoint curto. **NO-GO: não há como preparar um daemon isolado e comprovável nesta
máquina sem instalar software, usar o daemon real ou ampliar o Guardião. Nada foi executado
contra Docker, nada foi alterado (sem edição de código, perfil, política ou arquivo), nenhuma
implantação.**

## Evidência da verificação (somente leitura, sem contato com daemon)

- Engines/VMs alternativos ausentes no PATH: colima, limactl, lima, podman, orbctl, nerdctl,
  dockerd, containerd, qemu-system-aarch64, vfkit, krunkit, tart, multipass. Sem Homebrew com
  pacotes relevantes. Único aplicativo de contêineres: `Docker.app` (Docker Desktop), cujo único
  engine é o daemon real, com os containers e volumes reais.
- Virtualização do host disponível (`kern.hv_support=1`), mas não há runtime instalado que a use.
- Guardião: `docker` aceita somente `versao` e `validar-lightsail`; o sandbox da v3 nega rede,
  inclusive socket Unix. Conectar a qualquer daemon exige nova ação e nova permissão.

## Por que não improvisar

1. Segundo engine: exigiria baixar e instalar software e criar uma VM, algo não autorizado e
   fora do escopo desta unidade.
2. Docker-in-Docker (`docker:dind`): rodaria um contêiner privilegiado **no daemon real**; viola
   "não acessar o daemon real" e "sem privilégios excessivos"; isolamento não comprovável (mesmo
   kernel e VM do Docker Desktop).
3. Reutilizar componentes internos do Docker Desktop (`com.docker.virtualization`, `linuxkit`):
   interface privada, sem garantia de separação do estado real.
4. API Docker simulada (stub em socket Unix): é improvisação; só provaria o comportamento do
   Compose sobre um estado fabricado, não o estado real, e ainda exigiria permissão de socket
   no sandbox e nova ação no Guardião.

## Opções para decisão (nenhuma aplicada)

A) Autorizar instalar um engine isolado (ex.: Colima/Lima, VM local, sem custo de nuvem) mais uma
   ação fechada do Guardião e a permissão de um único socket Unix sintético. Exige revisão
   específica de justificativa e de integridade do software baixado.
B) Autorizar o stub de API, aceitando que prova só a semântica `--no-deps`/recriação do Compose
   sobre estado sintético.
C) Prova estática do escopo: `compose config` das composições base, v3 e rollback, mostrando
   que só o serviço `app` difere. Não prova o que seria recriado no estado real.

Estado inalterado: `testes` (448 aprovados) e `testes-rollback` (427) da 09D; dry-run bloqueado
por `API_DOCKER_INACESSIVEL`; perfil Lightsail e `compose_lightsail.py` intactos.
