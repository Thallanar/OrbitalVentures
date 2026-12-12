#include "PreflightScreen.h"

#include "ConsoleStyle.h"

#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SSpacer.h"

using namespace ConsoleStyle;

namespace
{
	constexpr float PreflightSettingsWidth = 400.0f;
	constexpr float PreflightPredictionWidth = 380.0f;
	constexpr float PreflightUnitWidth = 34.0f;
	constexpr float PreflightBarHeight = 3.0f;
	constexpr float PreflightGap = 12.0f;
	constexpr int32 PreflightPanelCount = 3; // a previsão do perfil escolhido, a do perfil sugerido e a do tempo

	const FLinearColor PreflightSliderBar = FLinearColor(1.0f, 1.0f, 1.0f, 0.25f);

	/** O botão de confirmar no verde da sala de controle, chapado como os outros elementos: mais claro sob o mouse. */
	const FButtonStyle& ConfirmButtonStyle()
	{
		static const FButtonStyle Style = FButtonStyle()
			.SetNormal(FSlateColorBrush(ConsoleNominal))
			.SetHovered(FSlateColorBrush(FLinearColor::LerpUsingHSV(ConsoleNominal, FLinearColor::White, 0.35f)))
			.SetPressed(FSlateColorBrush(ConsoleNominal * 0.7f))
			.SetNormalPadding(FMargin(0.0f))
			.SetPressedPadding(FMargin(0.0f));
		return Style;
	}

	const Vehicle::EPreflightField MissionFields[] = {
		Vehicle::EPreflightField::Payload,
		Vehicle::EPreflightField::TargetAltitude,
		Vehicle::EPreflightField::TargetInclination,
	};
	const Vehicle::EPreflightField ProfileFields[] = {
		Vehicle::EPreflightField::PitchoverAltitude,
		Vehicle::EPreflightField::PitchoverRate,
		Vehicle::EPreflightField::Aggressiveness,
	};

	const std::string& FieldText(const std::vector<std::string>& Values, Vehicle::EPreflightField Field)
	{
		static const std::string Empty;
		const size_t Index = static_cast<size_t>(Field);
		return Index < Values.size() ? Values[Index] : Empty;
	}
}

void SPreflightScreen::Construct(const FArguments& InArgs)
{
	Site = InArgs._Site;
	Source = InArgs._Source;
	OnSettingsChanged = InArgs._OnSettingsChanged;
	OnConfirm = InArgs._OnConfirm;
	if (Source)
	{
		View = Source();
	}
	// Os painéis recebem o mouse; o espaço vazio no meio, onde está o foguete, não.
	SetVisibility(EVisibility::SelfHitTestInvisible);

	ChildSlot
	[
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()
		[
			MakeHeader()
		]
		+ SVerticalBox::Slot().FillHeight(1.0f).Padding(16.0f)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()
			[
				SNew(SBox).WidthOverride(PreflightSettingsWidth)[MakeSettingsColumn()]
			]
			+ SHorizontalBox::Slot().FillWidth(1.0f)
			[
				SNew(SSpacer)
			]
			+ SHorizontalBox::Slot().AutoWidth()
			[
				SNew(SBox).WidthOverride(PreflightPredictionWidth)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(0.0f, 0.0f, 0.0f, PreflightGap)[MakePredictionPanel(0)]
					+ SVerticalBox::Slot().AutoHeight().Padding(0.0f, 0.0f, 0.0f, PreflightGap)[MakePredictionPanel(1)]
					// O tempo dos próximos dias; sem o relógio (-NoWeather), o painel fica vazio e escondido.
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(SBox).Visibility_Lambda([this] { return View.Readout.Panels.size() > 2 ? EVisibility::Visible : EVisibility::Collapsed; })
						[
							MakePredictionPanel(2)
						]
					]
				]
			]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.0f, 0.0f, 0.0f, 28.0f)
		[
			MakeFooter()
		]
	];
}

void SPreflightScreen::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	if (Source)
	{
		View = Source();
	}
}

TSharedRef<SWidget> SPreflightScreen::MakeHeader()
{
	return SNew(SBorder)
		.BorderImage(SolidBrush())
		.BorderBackgroundColor(ConsoleHeaderBackground)
		.Padding(FMargin(16.0f, 8.0f))
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(STextBlock).Text(ToText("PRÉ-VOO")).Font(Font("Bold", 11)).ColorAndOpacity(ConsoleText)
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(STextBlock)
					.Text_Lambda([this] { return ToText(View.Readout.Title); })
					.Font(Font("Regular", 10))
					.ColorAndOpacity(ConsoleLabel)
				]
			]
			+ SHorizontalBox::Slot().FillWidth(1.0f)
			[
				SNew(SSpacer)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SBorder)
				.BorderImage(SolidBrush())
				.BorderBackgroundColor_Lambda([this] { return FSlateColor(StatusColor(View.Readout.VerdictStatus)); })
				.Padding(FMargin(14.0f, 6.0f))
				[
					SNew(STextBlock)
					.Text_Lambda([this] { return ToText(View.Readout.Verdict); })
					.Font(Font("Bold", 12))
					.ColorAndOpacity(ConsoleChipText)
				]
			]
		];
}

TSharedRef<SWidget> SPreflightScreen::MakeSettingsColumn()
{
	TSharedRef<SVerticalBox> Mission = SNew(SVerticalBox);
	for (const Vehicle::EPreflightField Field : MissionFields)
	{
		Mission->AddSlot().AutoHeight().Padding(0.0f, 4.0f)[MakeField(Field)];
	}

	TSharedRef<SVerticalBox> Profile = SNew(SVerticalBox);
	Profile->AddSlot().AutoHeight().Padding(0.0f, 0.0f, 0.0f, 6.0f)[MakeFollowSuggestion()];
	for (const Vehicle::EPreflightField Field : ProfileFields)
	{
		Profile->AddSlot().AutoHeight().Padding(0.0f, 4.0f)[MakeField(Field)];
	}

	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0.0f, 0.0f, 0.0f, PreflightGap)
		[
			MakePanelFrame(ToText("MISSÃO"), Mission)
		]
		+ SVerticalBox::Slot().AutoHeight()
		[
			MakePanelFrame(ToText("PERFIL DE SUBIDA"), Profile)
		];
}

TSharedRef<SWidget> SPreflightScreen::MakeField(Vehicle::EPreflightField Field)
{
	const Vehicle::FPreflightFieldInfo Info = Vehicle::GetPreflightField(Field, Site);

	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Bottom)
			[
				SNew(STextBlock).Text(ToText(Info.Label)).Font(Font("Regular", 10)).ColorAndOpacity(ConsoleLabel)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom).Padding(0.0f, 0.0f, 10.0f, 1.0f)
			[
				// O valor sugerido ao lado do escolhido: dá para ver a distância entre os dois sem clicar em nada.
				SNew(STextBlock)
				.Text_Lambda([this, Field, Unit = Info.Unit]
				{
					const std::string& Suggested = FieldText(View.Readout.FieldSuggested, Field);
					return Suggested.empty() ? FText::GetEmpty() : ToText("sugerido " + Suggested + " " + Unit);
				})
				.Font(Font("Mono", 9))
				.ColorAndOpacity_Lambda([this, Field]
				{
					// Âmbar quando o escolhido se afasta do sugerido.
					const std::string& Suggested = FieldText(View.Readout.FieldSuggested, Field);
					const bool bDiffers = !Suggested.empty() && Suggested != FieldText(View.Readout.FieldValues, Field);
					return FSlateColor(bDiffers ? ConsoleCaution : ConsoleInactive);
				})
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom)
			[
				SNew(STextBlock)
				.Text_Lambda([this, Field] { return ToText(FieldText(View.Readout.FieldValues, Field)); })
				.Font(Font("Mono", 14))
				.ColorAndOpacity(ConsoleText)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom).Padding(6.0f, 0.0f, 0.0f, 1.0f)
			[
				SNew(SBox).WidthOverride(PreflightUnitWidth)
				[
					SNew(STextBlock).Text(ToText(Info.Unit)).Font(Font("Mono", 10)).ColorAndOpacity(ConsoleLabel)
				]
			]
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0.0f, 2.0f, PreflightUnitWidth + 6.0f, 0.0f)
		[
			SNew(SSlider)
			.MinValue(static_cast<float>(Info.Range.Min))
			.MaxValue(static_cast<float>(Info.Range.Max))
			.StepSize(static_cast<float>(Info.Range.Step))
			.MouseUsesStep(true)
			// Sem foco de teclado: Espaço e as setas continuam indo para o jogo.
			.IsFocusable(false)
			.SliderBarColor(PreflightSliderBar)
			.SliderHandleColor(ConsoleText)
			.Value_Lambda([this, Field] { return static_cast<float>(Vehicle::GetPreflightValue(View.Settings, Field)); })
			.OnValueChanged_Lambda([this, Field](float Value) { ChangeField(Field, Value); })
		];
}

TSharedRef<SWidget> SPreflightScreen::MakeFollowSuggestion()
{
	return SNew(SCheckBox)
		.IsFocusable(false)
		.IsChecked_Lambda([this] { return View.Settings.bFollowSuggestion ? ECheckBoxState::Checked : ECheckBoxState::Unchecked; })
		.OnCheckStateChanged_Lambda([this](ECheckBoxState State)
		{
			Vehicle::FPreflightSettings Settings = View.Settings;
			Settings.bFollowSuggestion = State == ECheckBoxState::Checked;
			View.Settings = Settings;
			if (OnSettingsChanged)
			{
				OnSettingsChanged(Settings);
			}
		})
		[
			SNew(STextBlock).Text(ToText("Seguir o perfil sugerido")).Font(Font("Regular", 10)).ColorAndOpacity(ConsoleText)
		];
}

void SPreflightScreen::ChangeField(Vehicle::EPreflightField Field, float DisplayValue)
{
	Vehicle::FPreflightSettings Settings = View.Settings;
	Vehicle::SetPreflightValue(Settings, Field, DisplayValue, Site);
	// O próprio quadro já mostra o valor novo, sem esperar a volta pelo jogo.
	View.Settings = Settings;
	if (OnSettingsChanged)
	{
		OnSettingsChanged(Settings);
	}
}

const Vehicle::FReadoutLine* SPreflightScreen::FindLine(int32 PanelIndex, int32 LineIndex) const
{
	const std::vector<Vehicle::FReadoutPanel>& Panels = View.Readout.Panels;
	if (PanelIndex < 0 || PanelIndex >= static_cast<int32>(Panels.size()))
	{
		return nullptr;
	}
	const std::vector<Vehicle::FReadoutLine>& Lines = Panels[PanelIndex].Lines;
	return LineIndex >= 0 && LineIndex < static_cast<int32>(Lines.size()) ? &Lines[LineIndex] : nullptr;
}

TSharedRef<SWidget> SPreflightScreen::MakePredictionPanel(int32 PanelIndex)
{
	check(PanelIndex < PreflightPanelCount);
	TSharedRef<SVerticalBox> Lines = SNew(SVerticalBox);
	for (int32 LineIndex = 0; LineIndex < MaxPanelLines; ++LineIndex)
	{
		Lines->AddSlot().AutoHeight().Padding(0.0f, 2.0f)[MakePanelLine(PanelIndex, LineIndex)];
	}

	// O título muda pouco, mas vem da leitura como o resto: a moldura é a mesma dos consoles.
	const std::vector<Vehicle::FReadoutPanel>& Panels = View.Readout.Panels;
	const FText Title = PanelIndex < static_cast<int32>(Panels.size()) ? ToText(Panels[PanelIndex].Title) : FText::GetEmpty();
	return MakePanelFrame(Title, Lines);
}

TSharedRef<SWidget> SPreflightScreen::MakePanelLine(int32 PanelIndex, int32 LineIndex)
{
	auto LineText = [this, PanelIndex, LineIndex](std::string Vehicle::FReadoutLine::*Field)
	{
		return [this, PanelIndex, LineIndex, Field]
		{
			const Vehicle::FReadoutLine* Line = FindLine(PanelIndex, LineIndex);
			return Line ? ToText(Line->*Field) : FText::GetEmpty();
		};
	};
	auto LineColor = [this, PanelIndex, LineIndex]
	{
		const Vehicle::FReadoutLine* Line = FindLine(PanelIndex, LineIndex);
		return FSlateColor(Line ? StatusColor(Line->Status) : ConsoleInactive);
	};

	return SNew(SVerticalBox)
		// As linhas reservadas e sem conteúdo somem: o painel da sugestão tem menos linhas que o da previsão.
		.Visibility_Lambda([this, PanelIndex, LineIndex]
		{
			return FindLine(PanelIndex, LineIndex) ? EVisibility::Visible : EVisibility::Collapsed;
		})
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Bottom)
			[
				SNew(STextBlock).Text_Lambda(LineText(&Vehicle::FReadoutLine::Label)).Font(Font("Regular", 10)).ColorAndOpacity(ConsoleLabel)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom)
			[
				SNew(STextBlock).Text_Lambda(LineText(&Vehicle::FReadoutLine::Value)).Font(Font("Mono", 14)).ColorAndOpacity_Lambda(LineColor)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom).Padding(6.0f, 0.0f, 0.0f, 1.0f)
			[
				SNew(SBox).WidthOverride(PreflightUnitWidth)
				[
					SNew(STextBlock).Text_Lambda(LineText(&Vehicle::FReadoutLine::Unit)).Font(Font("Mono", 10)).ColorAndOpacity(ConsoleLabel)
				]
			]
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0.0f, 3.0f, PreflightUnitWidth + 6.0f, 2.0f)
		[
			SNew(SBox)
			.HeightOverride(PreflightBarHeight)
			.Visibility_Lambda([this, PanelIndex, LineIndex]
			{
				const Vehicle::FReadoutLine* Line = FindLine(PanelIndex, LineIndex);
				return Line && Line->Fraction >= 0.0 ? EVisibility::Visible : EVisibility::Collapsed;
			})
			[
				SNew(SProgressBar)
				.Style(&BarStyle())
				.BorderPadding(FVector2D::ZeroVector)
				.Percent_Lambda([this, PanelIndex, LineIndex]
				{
					const Vehicle::FReadoutLine* Line = FindLine(PanelIndex, LineIndex);
					return TOptional<float>(Line ? static_cast<float>(FMath::Max(0.0, Line->Fraction)) : 0.0f);
				})
				.FillColorAndOpacity_Lambda(LineColor)
			]
		];
}

TSharedRef<SWidget> SPreflightScreen::MakeFooter()
{
	return SNew(SBorder)
		.BorderImage(SolidBrush())
		.BorderBackgroundColor(ConsoleHeaderBackground)
		.Padding(FMargin(18.0f, 10.0f))
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(STextBlock)
				.Text_Lambda([this] { return ToText(View.Readout.Notice); })
				.Font(Font("Regular", 12))
				.ColorAndOpacity(ConsoleText)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(18.0f, 0.0f, 0.0f, 0.0f)
			[
				SNew(SButton)
				.IsFocusable(false)
				.ButtonStyle(&ConfirmButtonStyle())
				.ContentPadding(FMargin(14.0f, 6.0f))
				.OnClicked_Lambda([this]
				{
					if (OnConfirm)
					{
						OnConfirm();
					}
					return FReply::Handled();
				})
				[
					SNew(STextBlock).Text(ToText("INICIAR CONTAGEM")).Font(Font("Bold", 12)).ColorAndOpacity(ConsoleChipText)
				]
			]
		];
}
