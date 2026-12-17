.pragma library

// Glifo do alto-falante para um nível de 0 a 1: cortado no mudo, sem ondas no zero, uma onda
// até a metade e duas acima disso.
function glyphFor(level, muted) {
    if (muted) {
        return "volume-off";
    }
    if (level <= 0) {
        return "volume-none";
    }
    return level < 0.5 ? "volume" : "volume-high";
}

// 100% no PulseAudio (PA_VOLUME_NORM, do protocolo).
var NORMAL_VOLUME = 65536;

// O nível depois de somar `delta` (em fração: 0,05 é 5%) a `level`, até `maximum`, em passos de
// 1%; -1 quando não há o que fazer. Subir com o nível já no limite, ou acima dele (outro programa
// pode ter posto 120%), nunca o abaixa, e descer dali anda um passo; um passo nulo não muda nada.
function stepLevel(level, delta, maximum) {
    if (delta === 0 || (delta > 0 && level >= maximum)) {
        return -1;
    }
    var next = Math.round((level + delta) * 100) / 100;
    // Descer de um nível acima do limite anda um passo, sem pular para o limite.
    return delta > 0 ? Math.min(maximum, next) : Math.max(0, next);
}

// Põe `device` (saída ou entrada do plasma-pa) no nível `value`, de 0 a `maximum` (1 é 100%):
// abaixar um volume que já estava acima do limite (posto por outro programa) não o faz pular para
// o limite, e subir o volume tira o mudo, como nos outros sistemas. Usado pela barra e pelas
// Configurações do Matiz.
function setLevel(device, value, maximum) {
    if (!device || !device.volumeWritable) {
        return;
    }
    var level = Math.max(0, Math.min(Math.max(maximum, device.volume / NORMAL_VOLUME), value));
    device.volume = Math.round(level * NORMAL_VOLUME);
    if (device.muted && level > 0) {
        device.muted = false;
    }
}
