#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Terrain/Biomes.h"
#include "Terrain/Heightfield.h"
#include "Terrain/Rivers.h"
#include "Terrain/Shoreline.h"

#include "BaseTerrainActor.generated.h"

class AExponentialHeightFog;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UTexture;
class UTexture2D;

/**
 * O chão próprio da base (M2.5, passo 4b): o relevo amostrado do Cesium (4a), preparado e desenhado em blocos de
 * 250 m, com colisão. O preparo e a malha são C++ puro (Terrain::, no BaseBuilding); este ator só os entrega ao motor.
 *
 * O relevo é suavizado (o Cesium aqui tem uns 30 m de resolução, e os triângulos dele apareciam), ganha relevo fino e
 * fica plano sob o pátio da plataforma. A borda não muda, para encostar no Cesium em volta, que é recortado na área.
 */
UCLASS()
class ORBITALVENTURES_API ABaseTerrainActor : public AActor
{
	GENERATED_BODY()

public:
	ABaseTerrainActor();

	virtual void Tick(float DeltaSeconds) override;

	/**
	 * Lê o relevo e monta a malha. FlatArea (m, eixos do mundo) fica plana na altura zero, como o pátio. RiversPath, se
	 * existir, traz os rios do sítio (Tools/Terrain/rios.py): eles são escavados no relevo e ganham a faixa de água.
	 */
	bool Build(const FString& HeightfieldPath, const FBox2D& FlatArea, const FString& RiversPath = FString());

	/** A área coberta, em metros nos eixos do mundo: é o recorte do Cesium. */
	FBox2D GetArea() const;

	const Terrain::FHeightfield& GetHeightfield() const { return Field; }

	/**
	 * Passa o chão para o material M_BaseGround, com a foto de satélite da área (Area em metros, eixos do mundo). Sem o
	 * material, o chão fica com a cor provisória.
	 */
	void ApplyPhoto(UTexture* Photo, UTexture* Classes, const FBox2D& Area);

	/**
	 * O entorno da vista da base (M2.5, passo 4c2): o relevo real em volta do mapa (HeightfieldPath, 20 × 20 km), o mar
	 * até o horizonte e uma névoa leve de distância. Montado escondido; SetHorizonVisible o mostra.
	 */
	void BuildSurroundings(const FString& HeightfieldPath);

	/** O material do entorno, com a foto de satélite da área maior (Area, em metros). */
	void ApplySurroundingsPhoto(UTexture* Photo, UTexture* Classes, const FBox2D& Area);

	/**
	 * O chão "do zero" (-GroundSource=regras): o mapa de tipos de chão e a guia de claro e escuro saem de regras sobre o
	 * relevo e a distância até a costa (Terrain::BuildRuleGroundMaps), e não da foto de satélite, no mapa e no entorno.
	 * Clearings (m) ganham terra batida em volta. Devolve o mapa de tipos do mapa, em bytes, e o lado dele em pixels,
	 * para a vegetação. Chame depois de BuildSurroundings.
	 */
	std::vector<uint8_t> BuildRuleGround(const TArray<FBox2D>& Clearings, int32& OutMapSize);

	/**
	 * Os ambientes do mapa (Terrain::BuildHabitatMap), para a vegetação: lidos do mapa de tipos de chão (ClassMap, MapSize
	 * pixels por lado, cobrindo MapArea em metros), com o relevo, a costa e os rios deste terreno.
	 */
	Terrain::FHabitatMap BuildHabitats(const Terrain::FBiomeSet& Biomes, const std::vector<uint8_t>& ClassMap, int32 MapSize,
		const FBox2D& MapArea) const;

	/** A área do entorno, em metros; inválida sem o entorno. */
	FBox2D GetSurroundingsArea() const;

	/** Mostra o horizonte (na vista da base, sem o Cesium) ou o esconde (no voo, com o Cesium). */
	void SetHorizonVisible(bool bVisible);

	/**
	 * Escurece tudo fora do mapa (o entorno e o mar), de 0 (normal) a 1 (o modo mapa da câmera da base), e tira a névoa
	 * de distância, que encobriria o mapa visto de longe.
	 */
	void SetOutsideDim(float Amount);

	/**
	 * O tempo no chão: o verdor da estação (somado ao das regras, Weather::SeasonalLush), o chão molhado (0 a 1) e a
	 * névoa a mais do dia (0 = a de sempre; 2 = o triplo).
	 */
	void SetWeather(float SeasonLush, float Wetness, float Haze);

	/**
	 * A neblina da chuva: Rain de 0 a 1 (a intensidade da chuva na tela) e a distância do olho ao ponto olhado (m). Com
	 * chuva, a névoa começa logo depois do ponto olhado, mais densa e mais alta: de longe, quando as gotas já sumiram, a
	 * chuva aparece como neblina. FogBank (0 a 1) é o nevoeiro do dia: denso desde perto, em qualquer zoom.
	 */
	void SetRainFog(float Rain, float FogBank, float ViewDistanceMeters);

	/**
	 * As sombras das nuvens no chão: a cobertura (a nebulosidade do dia, 0 a 1), quanto a sombra escurece, o vento que
	 * as leva (m/s para o leste e para o sul, os eixos do mundo) e o relógio delas (s).
	 */
	void SetClouds(float Coverage, float Darkness, float WindX, float WindY, float Time);

	/** A altura do mar, em metros: a parte mais baixa e plana do relevo amostrado. */
	double GetSeaLevel() const { return SeaLevel; }

private:
	UPROPERTY()
	TArray<TObjectPtr<UProceduralMeshComponent>> Chunks;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> GroundMaterial;

	UPROPERTY()
	TArray<TObjectPtr<UProceduralMeshComponent>> HorizonChunks;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> SurroundingsMaterial;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> SeaMaterial;

	float OutsideDim = 0.0f;

	UPROPERTY()
	TObjectPtr<UTexture> SurroundingsPhoto;

	UPROPERTY()
	TObjectPtr<UTexture> SurroundingsClasses;

	Terrain::FHeightfield Surroundings;

	UPROPERTY()
	TObjectPtr<UProceduralMeshComponent> Sea;

	UPROPERTY()
	TObjectPtr<AExponentialHeightFog> Fog;
	float WeatherHaze = 0.0f;
	float RainFog = 0.0f;
	float FogBankAmount = 0.0f;
	float RainFogViewDistance = 0.0f;  // m
	void UpdateFog();

	/**
	 * A distância à costa (m, positiva no mar) que Terrain::ShapeCoast usou no mapa e no entorno, juntadas numa textura
	 * (ShoreTexture) que o mar e o chão leem: o mar se recorta onde ela é negativa, e o chão pinta a areia molhada.
	 */
	Terrain::FHeightfield MapShore;
	Terrain::FHeightfield SurroundingsShore;

	/**
	 * Os rios do sítio (Tools/Terrain/rios.py), escavados no mapa e no entorno (Terrain::CarveRivers): o traçado, a
	 * distância até a beira deles em cada grade e as faixas de água. As do entorno só aparecem com o horizonte.
	 */
	std::vector<Terrain::FRiver> SiteRivers;
	std::vector<Terrain::FRiverPath> RiverPaths;
	Terrain::FRiverFields RiverFields;
	std::vector<Terrain::FRiverPath> SurroundingsRiverPaths;
	Terrain::FRiverFields SurroundingsRiverFields;

	/** A água dos rios: uma superfície por grade (a do mapa e a do entorno), com a textura dos campos e o material. */
	struct FRiverWater
	{
		TObjectPtr<UProceduralMeshComponent> Surface;
		TObjectPtr<UMaterialInstanceDynamic> Material;
		TObjectPtr<UTexture2D> Fields;
	};
	FRiverWater MapRiver;
	FRiverWater HorizonRiver;

	/** Os objetos da Unreal da água dos rios, guardados para o coletor de lixo não os levar. */
	UPROPERTY()
	TArray<TObjectPtr<UObject>> RiverObjects;

	/**
	 * Monta a água dos rios de Fields: a superfície (Terrain::BuildRiverSurface) a até Reach metros da beira, fora de
	 * Exclude, ZOffset metros acima da água, e a textura dos campos (R a beira, G e B a correnteza, A a meia largura).
	 */
	FRiverWater BuildRiverWater(const Terrain::FRiverFields& Fields, double Reach, const Terrain::FRiverBounds* Exclude,
		double ZOffset, bool bVisible);
	FVector2D ShoreMin = FVector2D::ZeroVector; // cm
	double ShoreSize = 0.0;                     // cm
	int32 ShoreCells = 0;

	/** Passa a textura da costa a um material (o mar, o chão do mapa ou o do entorno), se as duas existem. */
	void SetShoreParameters(UMaterialInstanceDynamic* Material) const;

	UPROPERTY()
	TObjectPtr<UTexture2D> ShoreTexture;

	/** O Sol da cena, para o brilho dele na água. */
	TWeakObjectPtr<AActor> SunLight;

	/** O relógio das ondas, em segundos de jogo: anda com a aceleração do tempo, como a fumaça. */
	double SeaTime = 0.0;

	void ApplyShore(const Terrain::FShoreDistance& Shore);

	double SeaLevel = 0.0;

	UPROPERTY()
	TObjectPtr<UTexture> PhotoTexture;

	UPROPERTY()
	TObjectPtr<UTexture> ClassTexture;

	Terrain::FHeightfield Field;
};
