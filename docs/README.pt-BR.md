# Amplificador Frahm para Home Assistant

[English](../README.md) · [Notas da versão](../CHANGELOG.md)

Integração **não oficial da comunidade** para o Frahm SLIM 4500 IoT. Adiciona um reprodutor de mídia local e um cartão Lovelace que acompanha o tema do Home Assistant. O projeto é independente da Frahm, da Tuya e do Home Assistant.

## Requisitos

- Home Assistant Core 2026.12.2 ou mais recente. O desenvolvimento usou o Home Assistant OS e um Frahm SLIM 4500 IoT com protocolo local Tuya 3.4.
- O Home Assistant precisa alcançar o amplificador pela rede local na porta TCP 6668. A redescoberta usa os anúncios UDP nas portas 6666, 6667 e 7000.
- Tenha o IP local, o ID Tuya e a chave local do seu amplificador. Obtenha as credenciais do próprio dispositivo, conforme o [guia do TinyTuya](https://github.com/jasonacox/tinytuya#setup-wizard---getting-local-keys). O controle pela integração é local. Ainda falta verificar se o firmware mantém o acesso LAN após ligar o amplificador com a internet bloqueada.

## Instalação

**Marketplace / HACS.** Depois da publicação, adicione `WillianContrimas/Frahm-HA` como repositório personalizado do tipo **Integração** e instale **Frahm Amplifier**. A listagem no catálogo depende de aprovação.

**Manual.** Copie a pasta completa `custom_components/frahm_amp` para `<config>/custom_components/frahm_amp`, incluindo `frontend`, `brand` e `translations`, e reinicie o Home Assistant.

Abra **Configurações → Dispositivos e serviços → Adicionar integração → Frahm Amplifier**. Informe o endereço de rede local, o ID e a chave. A configuração valida a conexão diretamente com o Frahm. Para trocar o IP, selecione **Reconfigurar** na integração existente. Se você usava uma versão de desenvolvimento com numeração superior, faça a primeira atualização pública pelo método manual e mantenha a entrada existente.

## Cartão do painel

A integração já inclui o JavaScript do cartão. Em **Configurações → Painéis → Recursos**, adicione o endereço abaixo como **Módulo JavaScript**. Se já houver um recurso Frahm em `/local/`, edite esse recurso. Após atualizar a integração, recarregue o painel.

```text
/frahm_amp/frahm-amplifier-card.js
```

Adicione **Frahm Amplifier** e escolha a entidade no editor, ou use o ID real no YAML:

```yaml
type: custom:frahm-amplifier-card
entity: media_player.frahm_4500_iot
```

## Funções

- Ligue, coloque em espera e acompanhe o estado de energia.
- Selecione **Bluetooth, AUX, Óptico, FM e USB**. Mantenha um pendrive legível conectado para usar USB.
- Use **+ / −** para ajustes relativos. Para habilitar a barra e o controle deslizante, abra a engrenagem, informe o volume atual do amplificador de **0 a 30** e clique em **Sincronizar**. A sincronização não altera o volume físico. O limite, o intervalo entre comandos e a estimativa são salvos.
- Use o botão de **mudo** para alternar o áudio. O amplificador não informa de forma confiável o estado real de mudo.
- Use **EQ** para avançar um preset. O amplificador não informa qual preset está ativo.
- Comandos locais de **SD e reprodução** ainda precisam de validação neste modelo.

Ajustes de volume fora do Home Assistant podem desatualizar a estimativa. Uma falha de transmissão também pode apagar a referência. Nesse caso, sincronize novamente. Com um limite menor que 30, o aumento de volume exige uma referência válida.

## Conexão e diagnóstico

Na integração Frahm, abra **Configurar** para escolher entre consultas periódicas e o modo persistente orientado a eventos. No modo persistente, use intervalo de consulta `0` para desativar as consultas periódicas, mantendo o heartbeat e as leituras sob demanda. Comece com heartbeat de 12 segundos. Se mudanças externas não aparecerem, configure uma consulta ocasional.

Ao abrir uma ocorrência, compartilhe apenas um trecho dos logs de `custom_components.frahm_amp` sem chaves, IDs, endereços ou credenciais. Mantenha o registro de pacotes do TinyTuya desativado.

Licença [MIT](../LICENSE). Os nomes das marcas e dos produtos pertencem aos respectivos titulares.
