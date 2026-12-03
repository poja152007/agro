(function () {
    "use strict";

    const statusBox = document.getElementById("voiceStatus");
    const SpeechRecognitionClass =
        window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognitionClass) {
        if (statusBox) {
            statusBox.hidden = false;
            statusBox.classList.add("error");
            statusBox.textContent =
                "Voice input is not supported in this browser. Please type the details.";
        }

        document.querySelectorAll(".voice-button").forEach(function (button) {
            button.disabled = true;
        });

        return;
    }

    let recognition = null;
    let activeButton = null;

    function showStatus(message, isError) {
        if (!statusBox) {
            return;
        }

        statusBox.hidden = false;
        statusBox.classList.toggle("error", Boolean(isError));
        statusBox.textContent = message;
    }

    function hideStatus() {
        if (statusBox) {
            statusBox.hidden = true;
            statusBox.classList.remove("error");
            statusBox.textContent = "";
        }
    }

    function stopListening() {
        if (recognition) {
            recognition.stop();
        }

        if (activeButton) {
            activeButton.classList.remove("listening");
        }

        activeButton = null;
    }

    document.querySelectorAll(".voice-button").forEach(function (button) {
        button.addEventListener("click", function () {
            const targetId = button.getAttribute("data-voice-target");
            const targetField = document.getElementById(targetId);

            if (!targetField) {
                return;
            }

            if (activeButton === button) {
                stopListening();
                hideStatus();
                return;
            }

            stopListening();
            hideStatus();

            recognition = new SpeechRecognitionClass();
            recognition.lang = "en-IN";
            recognition.interimResults = false;
            recognition.maxAlternatives = 1;

            activeButton = button;
            button.classList.add("listening");

            showStatus("Listening… Please speak clearly. / கேட்கிறது… தெளிவாகப் பேசுங்கள்.");

            recognition.onresult = function (event) {
                const spokenText = event.results[0][0].transcript.trim();

                if (spokenText) {
                    targetField.value = spokenText;
                    targetField.dispatchEvent(new Event("input", { bubbles: true }));
                    showStatus("Voice input added. Please check it before submitting.");
                }
            };

            recognition.onerror = function (event) {
                showStatus(
                    "Voice input could not be used. Please type the value manually. / குரல் உள்ளீட்டைப் பயன்படுத்த முடியவில்லை. கையால் உள்ளிடவும்.",
                    true
                );
            };

            recognition.onend = function () {
                if (activeButton) {
                    activeButton.classList.remove("listening");
                    activeButton = null;
                }
            };

            try {
                recognition.start();
            } catch (error) {
                showStatus(
                    "Microphone access is unavailable. Please type the value manually.",
                    true
                );
                activeButton = null;
            }
        });
    });
})();