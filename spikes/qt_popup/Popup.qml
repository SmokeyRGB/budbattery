import QtQuick
import QtQuick.Effects
import Budbattery

Window {
    id: popup

    // design doc: 380 px flyout
    readonly property int cardWidth: 380
    readonly property int shadowMargin: Theme.space.gutterXl

    flags: Qt.FramelessWindowHint | Qt.Tool | Qt.NoDropShadowWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    visible: false
    width: cardWidth + 2 * shadowMargin
    height: column.implicitHeight + 2 * Theme.space.pageMargin + 2 * shadowMargin

    // Closing in two steps: make the content transparent, then hide once that frame is on
    // screen. Hiding straight away leaves the last opaque frame in the window's buffer, and
    // Windows can show that stale frame for a moment on the next show, before the enter
    // animation. A fixed delay is used because the window's frameSwapped signal did not
    // reach a QML handler in this spike (PySide6 6.12.1, tested 2026-12-09).
    onActiveChanged: if (!active) dismiss()

    Shortcut {
        sequence: "Esc"
        onActivated: popup.dismiss()
    }

    Timer {
        id: hideLater
        interval: 100  // several frames at 60 Hz
        onTriggered: popup.hide()
    }

    function dismiss() {
        if (!visible || hideLater.running)
            return
        enter.stop()
        slide.opacity = 0
        hideLater.restart()
    }

    function show_at(x, y) {
        hideLater.stop()
        popup.x = x
        popup.y = y
        slide.opacity = 0
        slide.y = 6
        popup.show()
        popup.requestActivate()
        enter.restart()
    }

    function printMetrics() {
        for (const sample of ["11%", "88%"]) {
            metrics.text = sample
            console.log("metrics " + sample + " advanceWidth=" + metrics.advanceWidth)
        }
    }

    TextMetrics {
        id: metrics
        font.family: Theme.type.displayHero.family
        font.pixelSize: Theme.type.displayHero.pixelSize
        font.weight: Theme.type.displayHero.weight
        font.letterSpacing: Theme.type.displayHero.letterSpacing
        font.features: Theme.type.displayHero.tabular ? { "tnum": 1 } : {}
    }

    ParallelAnimation {
        id: enter
        NumberAnimation {
            target: slide
            property: "opacity"
            from: 0
            to: 1
            duration: Theme.motion.popupEnter.duration
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.motion.popupEnter.bezier.concat([1, 1])
        }
        NumberAnimation {
            target: slide
            property: "y"
            from: 6
            to: 0
            duration: Theme.motion.popupEnter.duration
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.motion.popupEnter.bezier.concat([1, 1])
        }
    }

    Item {
        id: slide
        width: parent.width
        height: parent.height

        // The shadow is drawn from a separate shape behind the card. A layer effect on the
        // card itself would render the card's text through a texture and blur it at
        // fractional scaling (125%, 150%).
        Rectangle {
            id: shadowSource
            anchors.fill: card
            radius: card.radius
            color: card.color

            layer.enabled: true
            layer.effect: MultiEffect {
                autoPaddingEnabled: true
                shadowEnabled: true
                shadowBlur: 1.0
                shadowVerticalOffset: 12
                shadowOpacity: Theme.dark ? 0.45 : 0.14
                shadowColor: Qt.rgba(0, 0, 0, 1)
            }
        }

        Rectangle {
            id: card
            anchors.fill: parent
            anchors.margins: popup.shadowMargin
            radius: Theme.radius.md
            color: Theme.dark ? Theme.color.surfaceContainerLow : Theme.color.surfaceContainerLowest
            border.width: 1
            border.color: Theme.color.outlineVariant

            Column {
                id: column
                x: Theme.space.pageMargin
                y: Theme.space.pageMargin
                width: parent.width - 2 * Theme.space.pageMargin
                spacing: Theme.space.gutterLg

                HeroCard {
                    width: parent.width
                }

                Item {
                    width: parent.width
                    height: 24

                    Text {
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        text: "Start with Windows"
                        color: Theme.color.onSurface
                        font.family: Theme.type.bodyMd.family
                        font.pixelSize: Theme.type.bodyMd.pixelSize
                        font.weight: Theme.type.bodyMd.weight
                        font.letterSpacing: Theme.type.bodyMd.letterSpacing
                        font.features: Theme.type.bodyMd.tabular ? { "tnum": 1 } : {}
                    }

                    Toggle {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }
        }
    }
}
