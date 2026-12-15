pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.private.mpris as Mpris

// Dados do player pelo módulo MPRIS do Plasma (privado; o mesmo do widget de mídia padrão,
// verificado no Plasma 6.8.4). Posição e duração chegam em microssegundos.
PlasmoidItem {
    id: root

    readonly property var player: mpris.currentPlayer
    readonly property bool playing: player !== null && player.playbackStatus === Mpris.PlaybackStatus.Playing

    Plasmoid.backgroundHints: PlasmaCore.Types.StandardBackground
    preferredRepresentation: fullRepresentation

    Mpris.Mpris2Model {
        id: mpris
    }
    Timer {
        interval: 1000
        repeat: true
        running: root.playing
        onTriggered: root.player.updatePosition()
    }

    fullRepresentation: PlayerView {
        hasPlayer: root.player !== null
        title: root.player ? root.player.track : ""
        artist: root.player ? root.player.artist : ""
        album: root.player ? root.player.album : ""
        artUrl: root.player ? root.player.artUrl : ""
        playing: root.playing
        position: root.player ? root.player.position / 1000 : 0
        length: root.player ? root.player.length / 1000 : 0
        canPrevious: root.player !== null && root.player.canGoPrevious
        canNext: root.player !== null && root.player.canGoNext
        shuffle: root.player !== null && root.player.shuffle === Mpris.ShuffleStatus.On
        repeat: root.player !== null && root.player.loopStatus !== Mpris.LoopStatus.None
            && root.player.loopStatus !== Mpris.LoopStatus.Unknown

        onPlayPause: root.player.PlayPause()
        onPrevious: root.player.Previous()
        onNext: root.player.Next()
        onToggleShuffle: root.player.shuffle = root.player.shuffle === Mpris.ShuffleStatus.On
            ? Mpris.ShuffleStatus.Off : Mpris.ShuffleStatus.On
        onToggleRepeat: root.player.loopStatus = root.player.loopStatus === Mpris.LoopStatus.None
            ? Mpris.LoopStatus.Playlist : Mpris.LoopStatus.None
        onRaise: {
            if (root.player.canRaise) {
                root.player.Raise();
            }
        }
        Layout.minimumWidth: 250
        Layout.minimumHeight: implicitHeight
    }
}
