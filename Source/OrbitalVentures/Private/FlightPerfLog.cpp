#include "FlightPerfLog.h"

#include "DynamicRHI.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "HAL/PlatformFileManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/App.h"
#include "Misc/DateTime.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"

namespace
{
	constexpr double PerfFlushInterval = 1.0; // s reais entre gravações no disco
}

FFlightPerfLog::FFlightPerfLog(const FString& Name)
{
	const FString Path = FPaths::ProjectSavedDir() / TEXT("Perf") / (Name + TEXT(".csv"));
	IPlatformFile& Platform = FPlatformFileManager::Get().GetPlatformFile();
	Platform.CreateDirectoryTree(*FPaths::GetPath(Path));
	File.Reset(Platform.OpenWrite(*Path));
	if (!File)
	{
		UE_LOG(LogFlight, Warning, TEXT("Registro de desempenho: nao deu para abrir %s"), *Path);
		return;
	}
	Pending = TEXT("unix_time,real_time,flight_time,phase,camera,warp,frame_ms,game_ms,render_ms,rhi_ms,gpu_ms,res_x,res_y\n");
	UE_LOG(LogFlight, Display, TEXT("Registro de desempenho em %s"), *FPaths::ConvertRelativePathToFull(Path));
}

FFlightPerfLog::~FFlightPerfLog()
{
	Flush();
}

void FFlightPerfLog::Record(double FlightTime, const TCHAR* Phase, const TCHAR* Camera, double TimeWarp)
{
	if (!File)
	{
		return;
	}
	const double RealTime = FPlatformTime::Seconds();
	const FIntPoint Resolution = FIntPoint(GSystemResolution.ResX, GSystemResolution.ResY);
	Pending += FString::Printf(TEXT("%.3f,%.3f,%.2f,%s,%s,%.0f,%.3f,%.3f,%.3f,%.3f,%.3f,%d,%d\n"),
		FDateTime::UtcNow().ToUnixTimestampDecimal(), RealTime, FlightTime, Phase, Camera, TimeWarp,
		FApp::GetDeltaTime() * 1000.0,
		FPlatformTime::ToMilliseconds(GGameThreadTime),
		FPlatformTime::ToMilliseconds(GRenderThreadTime),
		FPlatformTime::ToMilliseconds(GRHIThreadTime),
		FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)),
		Resolution.X, Resolution.Y);
	if (RealTime - LastFlush >= PerfFlushInterval)
	{
		Flush();
		LastFlush = RealTime;
	}
}

void FFlightPerfLog::Flush()
{
	if (!File || Pending.IsEmpty())
	{
		return;
	}
	const FTCHARToUTF8 Utf8(*Pending);
	File->Write(reinterpret_cast<const uint8*>(Utf8.Get()), Utf8.Length());
	File->Flush();
	Pending.Reset();
}
