#pragma once

#include "CoreMinimal.h"
#include "UObject/StrongObjectPtr.h"

#include <cstdint>
#include <vector>

class ASceneCapture2D;
class UTexture;
class UTexture2D;
class UTextureRenderTarget2D;
struct FImage;
class UWorld;

/**
 * A foto de satélite do chão da base, tirada ao abrir o jogo (M2.5, passo 4c). Uma câmera ortográfica olha a área de
 * cima e grava só a cor de base do terreno do Cesium, sem luz nem sombra, numa textura na memória de vídeo. O material
 * do chão da base usa essa textura como cor de fundo, e por isso a cor emenda com o Cesium em volta.
 *
 * A imagem do Cesium vem do Bing Maps, pelo Cesium ion, e não pode ser distribuída: a foto nunca vai para o
 * repositório. Ela fica no cache local da máquina (Saved/Cache/ChaoBase/), como o próprio Cesium guarda em disco os
 * pedaços de terreno e de imagem que baixa. Na primeira vez, o jogo a tira ao abrir e a grava no cache; das outras, ela
 * vem do cache no primeiro quadro. Apagar o arquivo faz o jogo tirar outra.
 */
class ORBITALVENTURES_API FGroundPhoto
{
public:
	/** Area em metros nos eixos do mundo; Resolution em pixels, por lado. CachePath recebe a foto quando ela sair. */
	FGroundPhoto(UWorld& World, const FBox2D& Area, int32 Resolution, const FString& CachePath);

	/** O arquivo do cache de uma área: o tamanho e a resolução entram no nome, e mudá-los faz tirar outra foto. */
	static FString CachePathFor(const FString& SiteName, const FBox2D& Area, int32 Resolution);

	/**
	 * A foto do cache, ou nulo se ela não existe. OutClasses recebe o mapa de tipos de chão tirado dela (veja
	 * Terrain::BuildGroundClassMap): é ele que guia o material. OutClassMap, se dado, recebe o mesmo mapa em bytes (RGBA,
	 * GetClassMapSize() pixels por lado), para a vegetação.
	 */
	static UTexture* LoadCached(const FString& CachePath, UTexture*& OutClasses, std::vector<uint8_t>* OutClassMap = nullptr);

	/** Os pixels por lado do mapa de tipos de chão. */
	static int32 GetClassMapSize();

	/**
	 * Uma textura com mipmaps a partir de bytes RGBA (Size × Size, linha a linha), como as do chão por regras
	 * (Terrain::BuildRuleGroundMaps): em sRGB para a guia, que faz o papel da foto, e linear para o mapa de tipos.
	 */
	static UTexture2D* MakeTextureFromRgba(const std::vector<uint8_t>& Rgba, int32 Size, bool bSRGB);
	~FGroundPhoto();

	/** Espera o Cesium carregar a área para a câmera da foto e então fotografa. Verdadeiro quando a foto está pronta. */
	bool Tick(UWorld& World, float DeltaSeconds);

	bool IsDone() const { return bDone; }

	/**
	 * Onde a câmera do jogo fica enquanto a foto não sai: no mesmo ponto da câmera que diz ao Cesium o que carregar.
	 * Com a câmera do jogo em outro lugar (a de solo, com zoom), o Cesium dividia o carregamento entre as duas, nunca
	 * chegava a 100%, e a foto saía borrada depois de um minuto.
	 */
	void GetViewPose(FVector& OutLocation, FRotator& OutRotation, float& OutFieldOfView) const;
	/** A foto pronta, com mipmaps para ser vista de longe sem tremer; nulo até ela sair. */
	UTexture* GetTexture() const;

	/** O mapa de tipos de chão (R mato, G areia, B terra), tirado da foto; nulo até ela sair. */
	UTexture* GetClassTexture() const;

	/** O mesmo mapa em bytes (RGBA, linha a linha, como Terrain::BuildGroundClassMap o faz); vazio até a foto sair. */
	const std::vector<uint8_t>& GetClassMap() const { return ClassMap; }
	const FBox2D& GetArea() const { return Area; }

private:
	void Release(UWorld& World);

	/**
	 * Uma textura com a cadeia inteira de mipmaps, calculada aqui: vista a quilômetros, a foto de 4096 pixels sem mipmaps
	 * serrilharia e tremeria. A média de cada 2 × 2 pixels é feita nos valores sRGB, uma aproximação que basta aqui.
	 */
	static UTexture2D* MakeMippedTexture(const FImage& Image, bool bSRGB = true);

	/** O mapa de tipos de chão de uma foto, como textura linear com mipmaps. */
	static UTexture2D* MakeClassTexture(const FImage& Photo, std::vector<uint8_t>* OutClassMap = nullptr);

	FBox2D Area;
	int32 Resolution = 0;
	TStrongObjectPtr<UTextureRenderTarget2D> Texture;
	TStrongObjectPtr<UTexture2D> Result;
	TStrongObjectPtr<UTexture2D> ClassResult;
	std::vector<uint8_t> ClassMap;
	TWeakObjectPtr<ASceneCapture2D> Capture;
	int32 CesiumCameraId = INDEX_NONE;
	double Clock = 0.0;
	FVector ViewLocation = FVector::ZeroVector;
	float ViewFieldOfView = 5.0f;
	bool bComplete = false; // o Cesium chegou a 100% antes da foto: só então ela vai para o cache
	bool bCaptured = false; // pediu a foto; ela sai no fim do quadro
	bool bDone = false;
	FString CachePath;
};
