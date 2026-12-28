import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Window {
    width: 800
    height: 480
    visible: true
    title: "Context"
    color: '#000000'
    visibility: Window.FullScreen

    ColumnLayout {
        id: mainLayout
        anchors.fill: parent
        anchors.margins: 10
        spacing: 0

        ColumnLayout {
            id: radioData
            Layout.alignment: Qt.AlignHCenter | Qt.AlignTop
            Layout.fillWidth: true
            spacing: 20

            RowLayout {
                id: mainRDRow
                // anchors.margins: 20
                Layout.alignment: Qt.AlignHCenter
                spacing: 20

                Text {
                    id: modeA
                    text: backend.mode_a
                    font.pointSize: 15
                    color: {
                        switch (backend.mode_a) {
                            case "CW":
                                return '#00ff00'

                            case "CW-R":
                                return '#ff7300'

                            case "LSB":
                            case "USB":
                                return '#006eff'

                            default:
                                return "#ffffff"
                        }
                    }
                }

                Rectangle {
                    id: filA
                    width: 50
                    height: 30
                    color:{
                        if (backend.fil_a == "A"){
                            return '#0066ff'
                        } else if (backend.fil_a == "B") {
                            return '#ff0000'
                        } else return '#000000'
                    }
                    Text {
                        id: filAText
                        text: backend.fil_a
                        font.pointSize: 15
                        color: "#ffffff"
                        anchors.centerIn: parent
                    }
                }

                ColumnLayout {
                    id: vfoA
                    Layout.alignment: Qt.AlignHCenter
                    Text {
                        id: vfoALabel
                        text: "VFO A"
                        font.pointSize: 10
                        color: "#ffffff"
                        Layout.alignment: Qt.AlignHCenter
                    }

                    Text {
                        id: freqA
                        text: backend.freq_a
                        font.pointSize: 25
                        color: "#ffffff"
                        Layout.alignment: Qt.AlignHCenter
                    }
                    
                    RowLayout {
                        id: focusA
                        spacing: 0

                        Rectangle {
                            id: focusA1
                            width: 80
                            height: 5
                            color: {
                                if (backend.rx_focus == "A") {
                                    return "#00ff00"
                                } else if (backend.tx_focus == "A" && backend.rx_focus == "B"){
                                    return "#ff0000"
                                }
                                return '#000000ff'
                            }
                        }

                        Rectangle {
                            id: focusA2
                            width: 80
                            height: 5
                            color: {
                                if (backend.rx_focus == "A" && backend.tx_focus == "B") {
                                    return "#00ff00"
                                } else if (backend.tx_focus == "A"){
                                    return "#ff0000"
                                }
                                return '#000000ff'
                            }
                        }
                    }           
                }


                ColumnLayout {
                    id: vfoB
                    Layout.alignment: Qt.AlignHCenter

                    Text {
                        id: vfoBLabel
                        text: "VFO B"
                        font.pointSize: 10
                        color: "#ffffff"
                        Layout.alignment: Qt.AlignHCenter
                    }

                    Text {
                        id: freqB
                        text: backend.freq_b
                        font.pointSize: 25
                        color: "#ffffff"
                        Layout.alignment: Qt.AlignHCenter
                    }

                    RowLayout {
                        id: focusB
                        spacing: 0

                        Rectangle {
                            id: focusB1
                            width: 75
                            height: 5
                            color: {
                                if (backend.rx_focus == "B") {
                                    return "#00ff00"
                                } else if (backend.tx_focus == "B" && backend.rx_focus == "A"){
                                    return "#ff0000"
                                }
                                return '#000000ff'
                            }
                        }

                        Rectangle {
                            id: focusB2
                            width: 75
                            height: 5
                            color: {
                                if (backend.rx_focus == "B" && backend.tx_focus == "A") {
                                    return "#00ff00"
                                } else if (backend.tx_focus == "B"){
                                    return "#ff0000"
                                }
                                return '#000000ff'
                            }
                        }
                    }
                }
                Rectangle {
                    id: filB
                    width: 50
                    height: 30
                    color:{
                        if (backend.fil_b == "A"){
                            return '#0066ff'
                        } else if (backend.fil_b == "B") {
                            return '#ff0000'
                        } else return '#000000'
                    }
                    Text {
                        id: filBText
                        text: backend.fil_b
                        font.pointSize: 15
                        color: "#ffffff"
                        anchors.centerIn: parent

                    }
                }

                Text {
                    id: modeB
                    text: backend.mode_b
                    font.pointSize: 15
                    color: {
                        switch (backend.mode_b) {
                            case "CW":
                                return '#00ff00'

                            case "CW-R":
                                return '#ff7300'

                            case "LSB":
                            case "USB":
                                return '#006eff'

                            default:
                                return "#ffffff"
                        }
                    }
                }
                
            }
        }

        RowLayout {
            id: midSection
            Layout.alignment: Qt.AlignHCenter
            Layout.fillHeight: true
        
            ColumnLayout {
                id: midCenterColumn
                spacing: 20

                Text {
                    id: jogStep
                    text: backend.jog_step + " Hz"
                    color: '#ff0000'
                    font.pointSize: 14
                    Layout.alignment: Qt.AlignHCenter
                }

                ColumnLayout {
                    id: jogMode
                    Layout.fillWidth: false

                    Rectangle {
                        id: jogOppFreq
                        implicitHeight: 50
                        implicitWidth: 150
                        Layout.fillWidth: true
                        border.width: 3
                        border.color: '#00aeff'
                        color: backend.jog_mode == 0 ? '#00aeff' : '#000000'

                        Text {
                            id: jogOppFreqText
                            anchors.centerIn: parent
                            text: "Opp Freq"
                            color: backend.jog_mode == 0 ? '#000000' : '#00aeff'
                            font.pointSize: 14
                        }
                    }

                        Rectangle {
                        id: jogMainFreq
                        implicitHeight: 50
                        implicitWidth: 150
                        Layout.fillWidth: true
                        border.width: 3
                        border.color: '#00aeff'
                        color: backend.jog_mode == 1 ? '#00aeff' : "#000000"

                        Text {
                            id: jogMainFreqText
                            anchors.centerIn: parent
                            text: "Main Freq"
                            color: backend.jog_mode == 1 ? "#000000" : '#00aeff'
                            font.pointSize: 14
                        }
                    }
                }

            }
        }


        ColumnLayout {
            id: rx_dsp
            Layout.alignment: Qt.AlignHCenter
            spacing: 20

            Button {
                id: binaural
                Text {
                    text: "Binaural"
                    font.pointSize: 16
                    color: backend.rx_dsp_mode == 1 ? '#000000': '#ffffff'
                    anchors.centerIn: parent
                }
                onClicked: {
                        if (backend.rx_dsp_mode == 0) {backend.switch_rx_dsp_mode(1);}
                        else if (backend.rx_dsp_mode == 1) {backend.switch_rx_dsp_mode(0);}
                    }

                background: Rectangle {
                    id: binauralStatus
                    implicitHeight: 75
                    implicitWidth: 250
                    
                    color: backend.rx_dsp_mode == 1 ? '#00ff0d' : '#474747'
                    
                }
            }
        }


        RowLayout {
            id: antennas
            Layout.alignment: Qt.AlignHCenter
            spacing: 20

            Button {
                id: ant0
                Text {
                    text: backend.ant0
                    font.pointSize: 16
                    color: '#ffffff'
                    anchors.centerIn: parent
                }
                onClicked: {
                        backend.switch_ant(0)
                    }

                background: Rectangle {
                    id: ant0Content
                    implicitHeight: 150
                    implicitWidth: 250
                    
                    color: backend.tx_ant == 0 ? '#ff0000' : '#474747'
                    
                }
            }   

            Button {
                id: ant1
                Text {
                    text: backend.ant1
                    font.pointSize: 16
                    color: '#ffffff'
                    anchors.centerIn: parent
                }
                onClicked: {
                        backend.switch_ant(1)
                    }

                background: Rectangle {
                    id: ant1Content
                    implicitHeight: 150
                    implicitWidth: 250
                    
                    color: backend.tx_ant == 1 ? '#ff0000' : '#474747'
                    
                }
            }   
        }
    }
}