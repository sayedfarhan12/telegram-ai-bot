import librosa
import numpy as np

class AudioAnalyzer:
    def __init__(self):
        pass

    def analyze(self, audio_path):
        """
        Extract audio features: volume (RMS), speed (tempo), clarity (spectral centroid).
        """
        y, sr = librosa.load(audio_path)

        # Volume: RMS energy
        rms = librosa.feature.rms(y=y)[0]
        volume = np.mean(rms)

        # Speed: Tempo (beats per minute approximation)
        tempo_result = librosa.beat.tempo(y=y, sr=sr)
        if isinstance(tempo_result, tuple) and len(tempo_result) == 2:
            tempo = tempo_result[0]
        else:
            tempo = tempo_result
        speed = float(tempo[0]) if isinstance(tempo, np.ndarray) else float(tempo)

        # Clarity: Spectral centroid (higher values indicate brighter, clearer sound)
        spectral_centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
        clarity = np.mean(spectral_centroid) / sr  # Normalize by sample rate

        return {
            "volume": float(volume),
            "speed": float(speed),
            "clarity": float(clarity)
        }