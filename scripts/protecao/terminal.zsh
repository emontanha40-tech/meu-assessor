# Indicador consultivo: comandos diretos continuam fora da proteção.
function precmd() {
  local ma_python="/Library/Frameworks/Python.framework/Versions/3.13/bin/python3"
  local ma_resultado
  ma_resultado=$("$ma_python" -B "$MA_RAIZ/scripts/ma.py" --ambiente "${MA_AMBIENTE:-indefinido}" validar 2>&1)
  local ma_estado=$?
  print -r -- "$ma_resultado"
  if (( ma_estado == 0 )); then
    PROMPT='%F{green}[MA | desenvolvimento | contexto OK]%f %~ %# '
  else
    PROMPT='%F{red}[MA | ALERTA DE CONTEXTO]%f %~ %# '
  fi
}
function ma() {
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -B "$MA_RAIZ/scripts/ma.py" "$@"
}
