#include "FlightVehicleActor.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Engine/DirectionalLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Flight/FlightSimulationSubsystem.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"
#include "Orbital/Atmosphere.h"
#include "Vehicle/Guidance.h"

namespace
{
	constexpr double VehicleMetersToCentimeters = 100.0;
	constexpr double SeaLevelPressure = 101325.0;     // Pa
	constexpr double StagePush = 150.0;               // cm/s: as molas da separação afastam o estágio para trás
	constexpr double StageSpinRate = 0.01;            // rad/s
	constexpr double FairingPush = 300.0;             // cm/s: cada metade sai para o seu lado
	constexpr double FairingSpinRate = 0.35;          // rad/s: as metades se abrem em volta da base, como pétalas
	constexpr double PlumeRampTime = 0.5;             // s de voo para a pluma acender ou apagar: o empuxo não some num instante
	constexpr double PayloadPush = 40.0;              // cm/s: as molas do adaptador empurram o satélite para a frente
	constexpr double PayloadSpinRate = 0.02;          // rad/s: o giro residual da soltura, que o satélite corrige depois
	constexpr double WingDeployDelay = 10.0;          // s depois da soltura, longe o bastante do estágio
	constexpr double WingDeployDuration = 20.0;       // s para cada asa ir de recolhida a aberta
	constexpr double WingTrackingRate = 3.0;          // graus/s com que cada asa gira para acompanhar o Sol
	// O controle de atitude do satélite: alguns segundos com o giro residual da soltura, a frenagem desse giro e o
	// apontamento do telescópio para a Terra, que ele mantém dali em diante.
	constexpr double PayloadTipOffTime = 10.0;        // s depois da soltura em que o controle liga
	constexpr double PayloadDetumbleTime = 20.0;      // s de frenagem do giro
	constexpr double PayloadDetumbleConstant = 5.0;   // s: o giro cai a 1/e nesse tempo
	constexpr double PayloadSlewRate = 2.0;           // graus/s ao apontar para a Terra
	constexpr double SatelliteCameraStandoff = 60.0;  // cm à frente do telescópio
	constexpr double OnboardCameraHeight = 1.5;       // m acima do plano de separação, no casco do 2º estágio
	constexpr double OnboardCameraStandoff = 0.4;     // m para fora do casco
	constexpr double OnboardCameraTilt = 8.0;         // graus para fora do eixo, para enxergar o casco de lado

	/** Nome de asset a partir do nome nos dados: só letras e números ("Harrier-1 Vac" vira "Harrier1Vac"). */
	FString ToAssetName(const std::string& Name)
	{
		FString Result;
		for (const TCHAR Character : FString(UTF8_TO_TCHAR(Name.c_str())))
		{
			if (FChar::IsAlnum(Character))
			{
				Result.AppendChar(Character);
			}
		}
		return Result;
	}

	/** Carrega /Game/Vehicles/<Folder>/<Asset>.<Asset>; sem o asset, devolve nulo em silêncio. */
	UStaticMesh* LoadVehicleMesh(const FString& Folder, const FString& Asset)
	{
		const FString Path = FString::Printf(TEXT("/Game/Vehicles/%s/%s.%s"), *Folder, *Asset, *Asset);
		return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
}

AFlightVehicleActor::AFlightVehicleActor()
{
	PrimaryActorTick.bCanEverTick = true;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	RootComponent = Root;
}

void AFlightVehicleActor::BuildFromDefinition(const Vehicle::FVehicleDef& Definition)
{
	const FString VehicleAsset = ToAssetName(Definition.Name);
	PlumeMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Effects/M_Plume.M_Plume"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	for (const Vehicle::FStageDef& Stage : Definition.Stages)
	{
		StageDiameters.Add(Stage.Diameter);
	}

	double BaseHeight = 0.0;
	for (int32 StageIndex = 0; StageIndex < static_cast<int32>(Definition.Stages.size()); ++StageIndex)
	{
		AddStage(VehicleAsset, StageIndex, Definition.Stages[StageIndex], BaseHeight);
		BaseHeight += Definition.Stages[StageIndex].Length;
	}
	PayloadBaseHeight = BaseHeight;
	if (Definition.FairingLength > 0.0 && !Definition.Stages.empty())
	{
		AddFairing(VehicleAsset, Definition, BaseHeight);
	}
}

void AFlightVehicleActor::AddPayload(const FString& Folder, const FString& Name)
{
	UStaticMesh* BusMesh = LoadVehicleMesh(Folder, FString::Printf(TEXT("SM_%s_Bus"), *Name));
	UStaticMesh* WingMesh = LoadVehicleMesh(Folder, FString::Printf(TEXT("SM_%s_SolarWing"), *Name));
	if (!BusMesh || !WingMesh)
	{
		UE_LOG(LogFlight, Warning, TEXT("Carga %s nao encontrada em /Game/Vehicles/%s: voo sem a carga visivel."), *Name, *Folder);
		return;
	}
	UStaticMeshComponent* Bus = AddPart(BusMesh, RootComponent);
	Bus->SetRelativeLocation(FVector(0.0, 0.0, PayloadBaseHeight * VehicleMetersToCentimeters));
	PayloadBus = Bus;
	// Recolhida: 90° em torno do X do socket, levando o +Y da asa para o −Z do corpo (contrato, seção do satélite).
	const FQuat Stowed(FVector::XAxisVector, -UE_HALF_PI);
	for (const TCHAR* Socket : {TEXT("Wing_A"), TEXT("Wing_B")})
	{
		UStaticMeshComponent* Wing = AddPart(WingMesh, Bus, Socket);
		Wing->SetRelativeRotation(Stowed);
		SolarWings.Add(Wing);
	}
}

bool AFlightVehicleActor::GetOnboardCameraTransform(FTransform& OutTransform) const
{
	if (StageParts.Num() < 2 || !StageParts[1])
	{
		return false;
	}
	const double Radius = 0.5 * StageDiameters[1];
	const double Tilt = FMath::DegreesToRadians(OnboardCameraTilt);
	// No espaço do estágio: olhando para −Z, inclinada para fora, com o "cima" da imagem apontando para fora do casco.
	const FVector Forward(FMath::Sin(Tilt), 0.0, -FMath::Cos(Tilt));
	const FVector Up(FMath::Cos(Tilt), 0.0, FMath::Sin(Tilt));
	const FTransform Local(FRotationMatrix::MakeFromXZ(Forward, Up).ToQuat(),
		FVector(Radius + OnboardCameraStandoff, 0.0, OnboardCameraHeight) * VehicleMetersToCentimeters);
	OutTransform = Local * StageParts[1]->GetComponentTransform();
	return true;
}

void AFlightVehicleActor::AddStage(const FString& VehicleAsset, int32 StageIndex, const Vehicle::FStageDef& Stage, double BaseHeight)
{
	const FString StageAsset = FString::Printf(TEXT("SM_%s_Stage%d"), *VehicleAsset, StageIndex + 1);
	UStaticMesh* StageMesh = LoadVehicleMesh(VehicleAsset, StageAsset);
	if (!StageMesh)
	{
		UE_LOG(LogFlight, Warning, TEXT("%s nao encontrado: estagio %d provisorio."), *StageAsset, StageIndex + 1);
		StageParts.Add(AddPlaceholderPart(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")),
			Stage.Diameter, Stage.Length, BaseHeight));
		return;
	}

	UStaticMeshComponent* StagePart = AddPart(StageMesh, RootComponent);
	StagePart->SetRelativeLocation(FVector(0.0, 0.0, BaseHeight * VehicleMetersToCentimeters));
	StageParts.Add(StagePart);

	// Os motores são peças próprias, uma por socket: a quantidade vem dos dados, não da malha.
	const FString EngineAsset = TEXT("SM_") + ToAssetName(Stage.Engine.Name);
	UStaticMesh* EngineMesh = LoadVehicleMesh(TEXT("Engines"), EngineAsset);
	if (!EngineMesh)
	{
		UE_LOG(LogFlight, Warning, TEXT("%s nao encontrado: estagio %d sem motores."), *EngineAsset, StageIndex + 1);
		return;
	}
	for (int32 EngineIndex = 0; EngineIndex < Stage.EngineCount; ++EngineIndex)
	{
		const FName SocketName(*FString::Printf(TEXT("Engine_%02d"), EngineIndex));
		const UStaticMeshSocket* Socket = StageMesh->FindSocket(SocketName);
		if (!Socket)
		{
			UE_LOG(LogFlight, Warning, TEXT("%s nao tem o socket %s."), *StageAsset, *SocketName.ToString());
			continue;
		}
		// Só a posição do socket: pelo contrato, todo socket tem o +Z da peça, e a rotação e a escala que o FBX
		// deixa nos empties não valem.
		UStaticMeshComponent* EnginePart = AddPart(EngineMesh, StagePart);
		EnginePart->SetRelativeLocation(Socket->RelativeLocation);
		AddPlume(EnginePart, EngineMesh, StageIndex, EngineIndex);
	}
}

void AFlightVehicleActor::AddPlume(UStaticMeshComponent* EnginePart, UStaticMesh* EngineMesh, int32 StageIndex, int32 EngineIndex)
{
	const UStaticMeshSocket* Exhaust = EngineMesh->FindSocket(TEXT("Exhaust"));
	UStaticMesh* Volume = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (!Exhaust || !Volume || !PlumeMaterial)
	{
		UE_LOG(LogFlight, Warning, TEXT("Motor sem pluma: falta o socket Exhaust, o cilindro da engine ou o M_Plume."));
		return;
	}

	FEnginePlume Plume;
	Plume.StageIndex = StageIndex;
	Plume.EngineIndex = EngineIndex;
	// O ponto mais largo do motor é a saída do bocal.
	Plume.ExitDiameter = 2.0 * EngineMesh->GetBounds().BoxExtent.X / VehicleMetersToCentimeters;
	Plume.Exhaust = Exhaust->RelativeLocation;
	Plume.Engine = EnginePart;

	// O cilindro é só a caixa onde o material desenha a chama como um volume: o núcleo afina para trás (a escala Z
	// negativa põe o z = -50 da malha no bocal), e o envelope sai do bocal e se abre. NozzleSide diz ao material
	// qual ponta da malha está no bocal.
	auto MakeLayer = [&](double NozzleSide, TObjectPtr<UStaticMeshComponent>& Component, TObjectPtr<UMaterialInstanceDynamic>& Material)
	{
		Component = AddPart(Volume, EnginePart);
		Component->SetCastShadow(false);
		// Sempre visível, com brilho zero quando o motor está apagado: a Unreal só desenha uma malha depois de
		// preparar o shader dela, e uma pluma escondida até a ignição só seria preparada no meio do voo.
		Material = UMaterialInstanceDynamic::Create(PlumeMaterial, this);
		Material->SetScalarParameterValue(TEXT("NozzleSide"), NozzleSide);
		Material->SetScalarParameterValue(TEXT("Intensity"), 0.0f);
		// Uma semente por motor: cada chama tremula e se rasga do seu jeito.
		Material->SetScalarParameterValue(TEXT("Seed"), static_cast<float>(StageIndex * 16 + EngineIndex) * 0.618f);
		Component->SetMaterial(0, Material);
	};
	MakeLayer(-1.0, Plume.Core, Plume.CoreMaterial);
	MakeLayer(1.0, Plume.Envelope, Plume.EnvelopeMaterial);
	Plumes.Add(Plume);
}

void AFlightVehicleActor::AddFairing(const FString& VehicleAsset, const Vehicle::FVehicleDef& Definition, double BaseHeight)
{
	for (const TCHAR* Half : {TEXT("A"), TEXT("B")})
	{
		const FString FairingAsset = FString::Printf(TEXT("SM_%s_Fairing_%s"), *VehicleAsset, Half);
		UStaticMesh* FairingMesh = LoadVehicleMesh(VehicleAsset, FairingAsset);
		if (!FairingMesh)
		{
			UE_LOG(LogFlight, Warning, TEXT("%s nao encontrado: carenagem provisoria."), *FairingAsset);
			for (UStaticMeshComponent* Part : FairingParts)
			{
				Part->DestroyComponent();
			}
			FairingParts.Reset();
			FairingParts.Add(AddPlaceholderPart(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cone.Cone")),
				Definition.Stages.back().Diameter, Definition.FairingLength, BaseHeight));
			return;
		}
		UStaticMeshComponent* FairingPart = AddPart(FairingMesh, RootComponent);
		FairingPart->SetRelativeLocation(FVector(0.0, 0.0, BaseHeight * VehicleMetersToCentimeters));
		FairingParts.Add(FairingPart);
	}
}

UStaticMeshComponent* AFlightVehicleActor::AddPart(UStaticMesh* Mesh, USceneComponent* Parent, FName Socket)
{
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetupAttachment(Parent, Socket);
	Part->SetStaticMesh(Mesh);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->RegisterComponent();
	AddInstanceComponent(Part);
	return Part;
}

UStaticMeshComponent* AFlightVehicleActor::AddPlaceholderPart(UStaticMesh* Mesh, double Diameter, double Length, double BaseHeight)
{
	UStaticMeshComponent* Part = AddPart(Mesh, RootComponent);
	// As formas básicas da engine medem 100 cm e têm o pivô no centro: escala 1 = 1 m.
	Part->SetRelativeScale3D(FVector(Diameter, Diameter, Length));
	Part->SetRelativeLocation(FVector(0.0, 0.0, (BaseHeight + 0.5 * Length) * VehicleMetersToCentimeters));
	return Part;
}

void AFlightVehicleActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	UWorld* World = GetWorld();
	UFlightSimulationSubsystem* Flight = World ? World->GetSubsystem<UFlightSimulationSubsystem>() : nullptr;
	if (!Flight || !Flight->HasFlight())
	{
		return;
	}

	// A frente do foguete (+X) aponta para o sul (+Y do mundo) da mesa à órbita, sem rolamento: na mesa, o
	// conduíte (−X) fica de frente para a torre, ao norte; no voo, as metades da carenagem se abrem para os lados
	// do plano da trajetória, e a câmera de bordo vê a Terra de lado.
	SetActorLocationAndRotation(Flight->GetVehicleWorldLocation(),
		FRotationMatrix::MakeFromZX(Flight->GetVehicleWorldDirection(), FVector::YAxisVector).Rotator());

	const Vehicle::FTelemetry Telemetry = Flight->GetSimulation()->GetTelemetry();
	// O estágio separado sai para trás, com os motores e as plumas apagadas; as metades da carenagem se abrem
	// para os lados. Daí em diante, cada peça segue a própria trajetória na simulação.
	for (; ReleasedStages < Telemetry.StageIndex && ReleasedStages < StageParts.Num(); ++ReleasedStages)
	{
		// O estágio gira em torno do meio, perto do centro de massa, e não do pivô na base.
		UStaticMeshComponent* Stage = StageParts[ReleasedStages];
		const FVector Middle = Stage->GetStaticMesh() ? Stage->GetStaticMesh()->GetBounds().Origin : FVector::ZeroVector;
		Release(*Flight, Stage, -GetActorUpVector() * StagePush, GetActorForwardVector(), StageSpinRate, Middle);
	}
	if (!bFairingReleased && !Telemetry.bFairingAttached && Flight->IsLaunched())
	{
		bFairingReleased = true;
		for (int32 Index = 0; Index < FairingParts.Num(); ++Index)
		{
			// A metade A fica em +Y e a B em −Y: cada uma é empurrada para o seu lado e gira com o topo para fora.
			const double Side = Index == 0 ? 1.0 : -1.0;
			Release(*Flight, FairingParts[Index], GetActorRightVector() * (Side * FairingPush), GetActorForwardVector(), -Side * FairingSpinRate, FVector::ZeroVector);
		}
	}

	// A carga se solta na soltura da simulação: o satélite sai para a frente, com as asas ainda recolhidas.
	if (!bPayloadReleased && PayloadBus && Flight->IsLaunched() && !Telemetry.bPayloadAttached)
	{
		bPayloadReleased = true;
		PayloadReleaseTime = Flight->GetSimulation()->GetTime();
		const FVector Middle = PayloadBus->GetStaticMesh() ? PayloadBus->GetStaticMesh()->GetBounds().Origin : FVector::ZeroVector;
		Release(*Flight, PayloadBus, GetActorUpVector() * PayloadPush, GetActorForwardVector(), PayloadSpinRate, Middle);
		PayloadBodyIndex = LooseParts.Num() > 0 ? LooseParts.Last().BodyIndex : INDEX_NONE;
		PayloadLooseIndex = LooseParts.Num() - 1;
	}

	UpdatePlumes(*Flight);
	UpdateLooseParts(*Flight);
	UpdateSolarWings(*Flight);
}

void AFlightVehicleActor::UpdateSolarWings(const UFlightSimulationSubsystem& Flight)
{
	if (!bPayloadReleased)
	{
		return;
	}
	// Da pose recolhida (90° em torno do X do socket) à aberta (rotação zero), começando e terminando devagar.
	const double Time = Flight.GetSimulation()->GetTime();
	const double Step = FMath::Max(0.0, Time - LastWingTime);
	LastWingTime = Time;
	const double Progress = FMath::Clamp((Time - PayloadReleaseTime - WingDeployDelay) / WingDeployDuration, 0.0, 1.0);
	const double Smooth = Progress * Progress * (3.0 - 2.0 * Progress);
	const FQuat Stowed(FVector::XAxisVector, -UE_HALF_PI);
	if (WingTracking.Num() != SolarWings.Num())
	{
		// Sem giro de acompanhamento até as asas abrirem. O FQuat da Unreal não se inicializa sozinho: um SetNum aqui
		// deixava lixo de memória na rotação, e as asas apareciam retorcidas logo na soltura.
		WingTracking.Init(FQuat::Identity, SolarWings.Num());
	}

	// Abertas, as asas giram em torno do próprio comprimento (o Y delas) até as células (o +Z) ficarem de frente
	// para o Sol, como o motor na base de cada asa de um satélite real. O corpo continua apontado para a Terra.
	const FVector SunDirection = GetSunDirection();
	for (int32 Index = 0; Index < SolarWings.Num(); ++Index)
	{
		UStaticMeshComponent* Wing = SolarWings[Index];
		if (Progress >= 1.0 && !SunDirection.IsNearlyZero() && Wing->GetAttachParent())
		{
			const FTransform Socket = Wing->GetAttachParent()->GetSocketTransform(Wing->GetAttachSocketName());
			const FVector SunLocal = Socket.InverseTransformVectorNoScale(SunDirection);
			const FVector Facing(SunLocal.X, 0.0, SunLocal.Z);
			if (!Facing.IsNearlyZero())
			{
				const FQuat Target = FRotationMatrix::MakeFromYZ(FVector::YAxisVector, Facing).ToQuat();
				const double Remaining = WingTracking[Index].AngularDistance(Target);
				const double MaxTurn = FMath::DegreesToRadians(WingTrackingRate) * Step;
				WingTracking[Index] = Remaining > MaxTurn && Remaining > UE_KINDA_SMALL_NUMBER
					? FQuat::Slerp(WingTracking[Index], Target, MaxTurn / Remaining)
					: Target;
			}
		}
		Wing->SetRelativeRotation(FQuat::Slerp(Stowed, FQuat::Identity, Smooth) * WingTracking[Index]);
	}
}

bool AFlightVehicleActor::GetExhaust(FExhaustState& OutState) const
{
	FVector Sum = FVector::ZeroVector;
	TArray<FVector, TInlineAllocator<16>> Nozzles;
	double Level = 0.0, Diameter = 0.0, Length = 0.0;
	for (const FEnginePlume& Plume : Plumes)
	{
		if (Plume.Level <= 0.0 || !Plume.Engine)
		{
			continue;
		}
		const FVector Nozzle = Plume.Engine->GetComponentTransform().TransformPosition(Plume.Exhaust);
		Nozzles.Add(Nozzle);
		Sum += Nozzle;
		Level = FMath::Max(Level, Plume.Level);
		Diameter = FMath::Max(Diameter, Plume.ExitDiameter);
		Length = FMath::Max(Length, Plume.EnvelopeLength);
	}
	if (Nozzles.IsEmpty())
	{
		return false;
	}
	OutState.Location = Sum / Nozzles.Num();
	double Spread = 0.0;
	for (const FVector& Nozzle : Nozzles)
	{
		Spread = FMath::Max(Spread, FVector::Dist(Nozzle, OutState.Location) / VehicleMetersToCentimeters);
	}
	OutState.Axis = -GetActorUpVector();
	OutState.Level = Level;
	OutState.Radius = Spread + 0.5 * Diameter;
	OutState.FlameLength = Length;
	OutState.Vacuum = PlumeVacuum;
	return true;
}

FVector AFlightVehicleActor::GetSunDirection()
{
	if (!Sun.IsValid())
	{
		TActorIterator<ADirectionalLight> It(GetWorld());
		if (It)
		{
			Sun = *It;
		}
	}
	// A luz aponta do Sol para a cena: o Sol fica do lado oposto.
	return Sun.IsValid() ? -Sun->GetActorForwardVector() : FVector::ZeroVector;
}

bool AFlightVehicleActor::GetPayloadView(FVector& OutCenter, FVector& OutAxis) const
{
	if (!bPayloadReleased || !PayloadBus)
	{
		return false;
	}
	const FVector Middle = PayloadBus->GetStaticMesh() ? PayloadBus->GetStaticMesh()->GetBounds().Origin : FVector::ZeroVector;
	OutCenter = PayloadBus->GetComponentTransform().TransformPosition(Middle);
	OutAxis = PayloadBus->GetUpVector();
	return true;
}

void AFlightVehicleActor::Release(UFlightSimulationSubsystem& Flight, USceneComponent* Part, const FVector& Push, const FVector& SpinAxis, double SpinRate, const FVector& SpinCenter)
{
	if (!Part)
	{
		return;
	}
	Part->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	FLoosePart Loose;
	Loose.Part = Part;
	Loose.SpinCenter = SpinCenter;
	// A simulação acompanha o ponto em torno do qual a peça gira.
	const FVector Center = Part->GetComponentTransform().TransformPosition(SpinCenter);
	Loose.BodyIndex = Flight.ReleaseLooseBody(Center - GetActorLocation(), Push);
	Loose.StartRotation = Part->GetComponentQuat();
	Loose.SpinAxis = SpinAxis.GetSafeNormal();
	Loose.SpinRate = SpinRate;
	Loose.ReleaseTime = Flight.GetSimulation()->GetTime();
	LooseParts.Add(Loose);
}

void AFlightVehicleActor::UpdateLooseParts(const UFlightSimulationSubsystem& Flight)
{
	const double Time = Flight.GetSimulation()->GetTime();
	for (int32 Index = 0; Index < LooseParts.Num(); ++Index)
	{
		const FLoosePart& Loose = LooseParts[Index];
		const FQuat Rotation = Index == PayloadLooseIndex
			? UpdatePayloadAttitude(Flight, Loose, Time)
			: FQuat(Loose.SpinAxis, Loose.SpinRate * (Time - Loose.ReleaseTime)) * Loose.StartRotation;
		const FVector Center = Flight.GetLooseBodyWorldLocation(Loose.BodyIndex);
		Loose.Part->SetWorldLocationAndRotation(Center - Rotation.RotateVector(Loose.SpinCenter * Loose.Part->GetComponentScale()), Rotation);
	}
}

FQuat AFlightVehicleActor::UpdatePayloadAttitude(const UFlightSimulationSubsystem& Flight, const FLoosePart& Loose, double Time)
{
	const double Since = Time - Loose.ReleaseTime;
	const double Step = FMath::Max(0.0, Time - LastAttitudeTime);
	LastAttitudeTime = Time;

	if (!bPayloadPointing)
	{
		// Giro residual da soltura e, depois que o controle liga, a frenagem: o ângulo acumulado tende a um limite.
		const double Spun = Since <= PayloadTipOffTime
			? Since
			: PayloadTipOffTime + PayloadDetumbleConstant * (1.0 - FMath::Exp(-(Since - PayloadTipOffTime) / PayloadDetumbleConstant));
		PayloadAttitude = FQuat(Loose.SpinAxis, Loose.SpinRate * Spun) * Loose.StartRotation;
		bPayloadPointing = Since >= PayloadTipOffTime + PayloadDetumbleTime;
		return PayloadAttitude;
	}

	// Apontado para a Terra: o telescópio (+Z do corpo) para baixo e a frente (+X) na direção do movimento.
	Orbital::FStateVector State;
	if (!Flight.GetLooseBodyInertialState(Loose.BodyIndex, State))
	{
		return PayloadAttitude;
	}
	const Vehicle::FNadirFrame Frame = Vehicle::NadirPointing(State.Position, State.Velocity);
	const FVector Origin = Flight.InertialToWorld(State.Position, Time);
	const FVector Down = (Flight.InertialToWorld(State.Position + Frame.Down, Time) - Origin).GetSafeNormal();
	const FVector Ahead = (Flight.InertialToWorld(State.Position + Frame.AlongTrack, Time) - Origin).GetSafeNormal();
	const FQuat Target = FRotationMatrix::MakeFromXZ(Ahead, Down).ToQuat();

	// Gira a no máximo PayloadSlewRate até lá; depois só acompanha a órbita.
	const double Remaining = PayloadAttitude.AngularDistance(Target);
	const double MaxTurn = FMath::DegreesToRadians(PayloadSlewRate) * Step;
	PayloadAttitude = Remaining > MaxTurn && Remaining > UE_KINDA_SMALL_NUMBER
		? FQuat::Slerp(PayloadAttitude, Target, MaxTurn / Remaining)
		: Target;
	PayloadAttitude.Normalize();
	return PayloadAttitude;
}

bool AFlightVehicleActor::GetSatelliteCameraTransform(FTransform& OutTransform) const
{
	if (!bPayloadReleased || !PayloadBus || !PayloadBus->DoesSocketExist(TEXT("Aperture")))
	{
		return false;
	}
	// No telescópio, olhando para onde ele aponta (+Z do socket), com o +X do satélite para cima na imagem.
	const FTransform Aperture = PayloadBus->GetSocketTransform(TEXT("Aperture"));
	const FVector Look = Aperture.GetUnitAxis(EAxis::Z);
	OutTransform = FTransform(FRotationMatrix::MakeFromXZ(Look, Aperture.GetUnitAxis(EAxis::X)).ToQuat(),
		Aperture.GetLocation() + Look * SatelliteCameraStandoff);
	return true;
}

void AFlightVehicleActor::UpdatePlumes(const UFlightSimulationSubsystem& Flight)
{
	const Vehicle::FTelemetry Telemetry = Flight.GetSimulation()->GetTelemetry();
	const bool bBurning = Flight.IsLaunched() && Telemetry.ThrustAcceleration > 0.0 && Telemetry.Throttle > 0.0;
	// Vácuo de 0 (no nível do mar) a 1: sem ar em volta, o gás se expande e a pluma se abre e fica mais tênue.
	const double Vacuum = 1.0 - FMath::Clamp(Orbital::SampleEarthAtmosphere(Telemetry.Altitude).Pressure / SeaLevelPressure, 0.0, 1.0);
	// A pluma segue o empuxo com um atraso curto, em tempo de voo: no corte, ela encolhe e apaga em meio segundo.
	const double Now = Flight.GetSimulation()->GetTime();
	const double Step = FMath::Max(0.0, Now - LastPlumeTime) / PlumeRampTime;
	LastPlumeTime = Now;
	PlumeVacuum = Vacuum;

	for (FEnginePlume& Plume : Plumes)
	{
		const bool bLit = bBurning && Plume.StageIndex == Telemetry.StageIndex && Plume.EngineIndex < Telemetry.ActiveEngines;
		const double Target = bLit ? Telemetry.Throttle : 0.0;
		Plume.Level = Target > Plume.Level ? FMath::Min(Target, Plume.Level + Step) : FMath::Max(Target, Plume.Level - Step);
		if (Plume.Level <= 0.0)
		{
			Plume.CoreMaterial->SetScalarParameterValue(TEXT("Intensity"), 0.0f);
			Plume.EnvelopeMaterial->SetScalarParameterValue(TEXT("Intensity"), 0.0f);
			continue;
		}
		const double D = Plume.ExitDiameter;
		const double Reach = 0.3 + 0.7 * Plume.Level; // a pluma encolhe junto com o empuxo
		const double CoreLength = D * (8.0 - 5.0 * Vacuum) * Reach;
		// Ao nível do mar, os envelopes dos motores vizinhos se encostam e as chamas se juntam numa só.
		const double EnvelopeLength = D * (22.0 + 10.0 * Vacuum) * Reach;
		const double EnvelopeWidth = D * (5.0 + 1.5 * Vacuum);
		Plume.EnvelopeLength = EnvelopeLength;
		// As formas básicas medem 1 m com o pivô no centro: escala em metros, e meio comprimento para trás do bocal.
		Plume.Core->SetRelativeScale3D(FVector(0.95 * D, 0.95 * D, -CoreLength));
		Plume.Core->SetRelativeLocation(Plume.Exhaust - FVector(0.0, 0.0, 0.5 * CoreLength * VehicleMetersToCentimeters));
		Plume.Envelope->SetRelativeScale3D(FVector(EnvelopeWidth, EnvelopeWidth, EnvelopeLength));
		Plume.Envelope->SetRelativeLocation(Plume.Exhaust - FVector(0.0, 0.0, 0.5 * EnvelopeLength * VehicleMetersToCentimeters));

		// Os diamantes de choque: um a cada ~1,2 diâmetro do bocal no núcleo, visíveis só com ar em volta. Com a
		// pressão de fora caindo, o jato se abre e eles se esticam e somem (a 40% de vácuo, uns 4 km, já foram).
		Plume.CoreMaterial->SetScalarParameterValue(TEXT("DiamondCount"), CoreLength / (1.2 * D));
		Plume.CoreMaterial->SetScalarParameterValue(TEXT("DiamondStrength"), FMath::Clamp(1.0 - Vacuum / 0.4, 0.0, 1.0));
		// A turbulência é medida na largura: o comprimento em larguras diz quantas manchas cabem ao longo da chama.
		Plume.CoreMaterial->SetScalarParameterValue(TEXT("LengthFreq"), 2.0 * CoreLength / (0.95 * D));
		Plume.EnvelopeMaterial->SetScalarParameterValue(TEXT("LengthFreq"), 2.0 * EnvelopeLength / EnvelopeWidth);
		Plume.EnvelopeMaterial->SetScalarParameterValue(TEXT("NozzleFrac"), D / EnvelopeWidth);
		// Ao nível do mar, a chama se abre aos poucos depois do bocal; sem ar em volta, se abre de uma vez.
		Plume.EnvelopeMaterial->SetScalarParameterValue(TEXT("Expansion"), FMath::Lerp(3.0, 6.0, Vacuum));
		Plume.EnvelopeMaterial->SetScalarParameterValue(TEXT("Falloff"), 0.8);
		Plume.EnvelopeMaterial->SetScalarParameterValue(TEXT("Turbulence"), 1.0);
		Plume.CoreMaterial->SetScalarParameterValue(TEXT("Intensity"), 22.0 * Plume.Level);
		// Ao nível do mar, as chamas dos nove motores se somam: o envelope de cada um é fraco, ou a soma estoura.
		Plume.EnvelopeMaterial->SetScalarParameterValue(TEXT("Intensity"), FMath::Lerp(2.5, 1.0, Vacuum) * Plume.Level);
	}
}
