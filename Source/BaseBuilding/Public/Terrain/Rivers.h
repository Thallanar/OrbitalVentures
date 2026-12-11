#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "Terrain/BaseBuildingApi.h"
#include "Terrain/Heightfield.h"
#include "Terrain/TerrainMesh.h"

// Os rios do sítio: o traçado vem do OpenStreetMap (Tools/Terrain/rios.py grava o arquivo), e daqui sai o leito escavado
// no relevo, o nível da água ao longo dele e a faixa de água que a Unreal desenha. Serve para qualquer sítio. É C++
// puro, testado fora do motor.
namespace Terrain
{
	/** Um curso d'água como o arquivo o traz: os pontos (m, X leste, Y sul), da nascente à foz. */
	struct FRiver
	{
		std::string Kind;   // river, stream, tidal_channel ou canal
		double Width = 0.0; // m
		std::vector<double> X;
		std::vector<double> Y;
	};

	/** Lê o arquivo de Tools/Terrain/rios.py: uma linha por curso d'água, "<tipo> <largura> x0 y0 x1 y1 ...". */
	BASEBUILDING_API bool LoadRivers(const std::string& Path, std::vector<FRiver>& OutRivers, std::string* Error = nullptr);

	/** Um ponto do rio pronto: no eixo, a cada Spacing metros. */
	struct FRiverSample
	{
		double X = 0.0;
		double Y = 0.0;
		double Level = 0.0;     // m, a superfície da água
		double Along = 0.0;     // m desde a nascente
		double HalfWidth = 0.0; // m, do eixo à beira da água
		double DirX = 1.0;      // a direção da correnteza, unitária
		double DirY = 0.0;
		double Depth = 0.0;     // m, o fundo no eixo abaixo da água (menor onde o rio afina)
	};

	struct FRiverPath
	{
		std::vector<FRiverSample> Samples;
		/** O rio (índice na lista de CarveRivers) em que o começo ou o fim deste deságua; −1 numa ponta solta. */
		int JoinStart = -1;
		int JoinEnd = -1;
	};

	/** As medidas do leito, em metros. */
	struct FRiverCarve
	{
		double Spacing = 2.5;       // entre os pontos do eixo
		double SeaWater = 0.0;      // a superfície do mar: a água do rio nunca fica abaixo dela
		double BedDepth = 1.5;      // o fundo, no eixo, abaixo da água
		double EdgeDepth = 0.35;    // a margem, a Margin além da beira, ainda abaixo da água
		double Margin = 2.0;        // a água cobre a margem até aqui além da beira: o material da água recorta a beira
		double BankSlope = 0.3;     // a subida da margem, depois disso, até o relevo
		double Smoothing = 80.0;    // o nível da água é a média nesta distância ao longo do rio
		double MouthWiden = 2.0;    // perto do mar (a água a menos de MouthRise acima dele), o rio alarga até este fator
		double MouthRise = 2.0;
		double WidthVariation = 0.2; // a largura varia isto para cada lado, devagar, ao longo do rio
		double Taper = 40.0;        // uma ponta solta (a nascente) afina até nada nesta distância
		double JoinSink = 0.03;     // a ponta que entra noutro rio fica isto abaixo da água dele, coberta por ela...
		double JoinRamp = 60.0;     // ...chegando a esse nível aos poucos, nesta distância antes do encontro
	};

	/** Os campos dos rios na grade do relevo, do ponto do eixo mais perto (pela beira) de cada ponto da grade. */
	struct FRiverFields
	{
		FHeightfield Banks;     // m até a beira da água: negativa dentro do rio, 1e4 longe dos rios
		FHeightfield Levels;    // m, o nível da água (−1e4 longe dos rios)
		FHeightfield DirX;      // a direção da correnteza, unitária
		FHeightfield DirY;
		FHeightfield HalfWidth; // m, a meia largura do rio ali
		bool IsEmpty() const { return Banks.IsEmpty(); }
	};

	/**
	 * Escava os rios no relevo. O traçado vira uma curva suave (Catmull-Rom) com um ponto a cada Spacing; o nível da
	 * água sai do fundo do vale ao longo do eixo, suavizado e sempre descendo para a foz, sem ficar abaixo do mar. Os
	 * rios são tratados do mais largo ao mais estreito: a ponta de um que cai na água de outro termina dentro dela,
	 * chegando em rampa ao nível dele (um afluente, ou um braço que sai e volta); uma ponta solta (a nascente) afina até
	 * nada. O leito só abaixa o relevo, nunca o levanta. OutFields, se dado, recebe os campos dos rios na grade.
	 */
	BASEBUILDING_API std::vector<FRiverPath> CarveRivers(FHeightfield& Field, const std::vector<FRiver>& Rivers,
		const FRiverCarve& Params, FRiverFields* OutFields = nullptr);

	/**
	 * O mar sobe pelos estuários: onde a água de um rio já está no nível do mar (até SeaWater + Tolerance), o canal dele
	 * passa a contar como mar na distância à costa (ShoreDistance, positiva no mar, da mesma grade). Assim a foz é água
	 * do mar, calma, e a água do rio começa onde ela sobe do nível do mar, sem dois sistemas de água um sobre o outro.
	 */
	BASEBUILDING_API void MergeEstuaries(FHeightfield& ShoreDistance, const FRiverFields& Fields, double SeaWater,
		double Tolerance = 0.05);

	/** Uma área retangular, em metros, nos eixos do mundo. */
	struct FRiverBounds
	{
		double MinX = 0.0, MinY = 0.0, MaxX = 0.0, MaxY = 0.0;
		bool Contains(double X, double Y) const { return X >= MinX && X <= MaxX && Y >= MinY && Y <= MaxY; }
	};

	/**
	 * A superfície da água de todos os rios de uma vez: os quadrados da grade dos campos com algum canto a menos de Reach
	 * metros da beira, cada vértice na altura da água ali (mais ZOffset). Fora de Exclude, se dado (o entorno não cobre o
	 * mapa). A beira é desenhada pelo material, pelo campo Banks. Uma superfície só, e não uma faixa por rio: nos
	 * encontros, as faixas recortadas deixavam sempre uma borda, um degrau ou uma linha entre as duas águas.
	 */
	BASEBUILDING_API FTerrainMeshData BuildRiverSurface(const FRiverFields& Fields, double Reach,
		const FRiverBounds* Exclude = nullptr, double ZOffset = 0.0);
}
