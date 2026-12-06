#pragma once

#include "CoreMinimal.h"
#include "Templates/UniquePtr.h"

class IFileHandle;

/**
 * Registro de desempenho, quadro a quadro, para medir o jogo (M2.5): o tempo do quadro, das linhas de execução do
 * jogo, de renderização e do RHI, e o da GPU, com a fase do voo, a câmera e a aceleração do tempo de cada quadro.
 * Vai para Saved/Perf/<nome>.csv, gravado a cada segundo: se a GPU cair no meio, o que veio antes fica.
 *
 * A hora do relógio (Unix) de cada linha deixa juntar o registro do nvidia-smi, que mede a memória de vídeo de fora.
 * Tools/Perf/summarize.py resume o arquivo por fase.
 */
class ORBITALVENTURES_API FFlightPerfLog
{
public:
	explicit FFlightPerfLog(const FString& Name);
	~FFlightPerfLog();

	bool IsOpen() const { return File.IsValid(); }

	/** Um quadro. Os tempos das linhas de execução e da GPU são os do motor, que chegam com um ou dois quadros de atraso. */
	void Record(double FlightTime, const TCHAR* Phase, const TCHAR* Camera, double TimeWarp);

private:
	void Flush();

	TUniquePtr<IFileHandle> File;
	FString Pending;
	double LastFlush = 0.0;
};
