#include "FlightConsoles.h"

#include "Brushes/SlateColorBrush.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
	// Cores da sala de controle, em sRGB: verde, âmbar e vermelho para go, atenção e falha.
	const FLinearColor ConsoleNominal = FLinearColor::FromSRGBColor(FColor(0x5B, 0xE0, 0x84));
	const FLinearColor ConsoleCaution = FLinearColor::FromSRGBColor(FColor(0xFF, 0xB8, 0x30));
	const FLinearColor ConsoleWarning = FLinearColor::FromSRGBColor(FColor(0xFF, 0x4A, 0x3D));
	const FLinearColor ConsoleInactive = FLinearColor::FromSRGBColor(FColor(0x6E, 0x78, 0x80));
	const FLinearColor ConsoleText = FLinearColor::FromSRGBColor(FColor(0xE4, 0xEA, 0xEE));
	const FLinearColor ConsoleLabel = FLinearColor::FromSRGBColor(FColor(0x9A, 0xA6, 0xAF));
	const FLinearColor ConsoleRule = FLinearColor(1.0f, 1.0f, 1.0f, 0.14f);
	const FLinearColor ConsolePanelBackground = FLinearColor(0.004f, 0.006f, 0.008f, 0.78f);
	const FLinearColor ConsoleHeaderBackground = FLinearColor(0.002f, 0.003f, 0.004f, 0.88f);
	const FLinearColor ConsoleChipText = FLinearColor::FromSRGBColor(FColor(0x08, 0x0B, 0x0D));

	constexpr float ConsoleLeftColumnWidth = 320.0f;
	constexpr float ConsoleRightColumnWidth = 360.0f;
	constexpr float ConsoleUnitWidth = 34.0f;
	constexpr float ConsoleEventClockWidth = 92.0f;
	constexpr float ConsoleBarHeight = 3.0f;
	constexpr float ConsoleGap = 12.0f;

	FText ToText(const std::string& Utf8)
	{
		return FText::FromString(FString(UTF8_TO_TCHAR(Utf8.c_str())));
	}

	FLinearColor StatusColor(Vehicle::EReadoutStatus Status)
	{
		switch (Status)
		{
		case Vehicle::EReadoutStatus::Inactive: return ConsoleInactive;
		case Vehicle::EReadoutStatus::Nominal: return ConsoleNominal;
		case Vehicle::EReadoutStatus::Caution: return ConsoleCaution;
		case Vehicle::EReadoutStatus::Warning: return ConsoleWarning;
		}
		return ConsoleText;
	}

	FSlateFontInfo Font(const char* Typeface, int32 Size)
	{
		return FCoreStyle::GetDefaultFontStyle(Typeface, Size);
	}

	const FSlateBrush* SolidBrush()
	{
		return FCoreStyle::Get().GetBrush("WhiteBrush");
	}

	const FProgressBarStyle& BarStyle()
	{
		static const FProgressBarStyle Style = FProgressBarStyle()
			.SetBackgroundImage(FSlateColorBrush(FLinearColor(1.0f, 1.0f, 1.0f, 0.10f)))
			.SetFillImage(FSlateColorBrush(FLinearColor::White))
			.SetMarqueeImage(FSlateColorBrush(FLinearColor::White));
		return Style;
	}

	TSharedRef<SWidget> MakeRule()
	{
		return SNew(SBox).HeightOverride(1.0f)
			[
				SNew(SBorder).BorderImage(SolidBrush()).BorderBackgroundColor(ConsoleRule)
			];
	}

	TSharedRef<SWidget> MakePanelFrame(const FText& Title, const TSharedRef<SWidget>& Body)
	{
		return SNew(SBorder)
			.BorderImage(SolidBrush())
			.BorderBackgroundColor(ConsolePanelBackground)
			.Padding(FMargin(14.0f, 10.0f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(STextBlock).Text(Title).Font(Font("Bold", 10)).ColorAndOpacity(ConsoleLabel)
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0.0f, 6.0f, 0.0f, 6.0f)
				[
					MakeRule()
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					Body
				]
			];
	}
}

void SFlightConsoles::Construct(const FArguments& InArgs)
{
	Source = InArgs._Source;
	// A sala de controle só mostra: cliques passam para o jogo.
	SetVisibility(EVisibility::HitTestInvisible);
	if (Source)
	{
		Readout = Source();
	}
	RebuildLayout();
}

void SFlightConsoles::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);

	if (!Source)
	{
		return;
	}
	Readout = Source();
	if (ComputeLayoutShape() != LayoutShape)
	{
		RebuildLayout();
	}
}

TArray<int32> SFlightConsoles::ComputeLayoutShape() const
{
	TArray<int32> Shape;
	Shape.Add(static_cast<int32>(Readout.Panels.size()));
	for (const Vehicle::FReadoutPanel& Panel : Readout.Panels)
	{
		Shape.Add(static_cast<int32>(Panel.Lines.size()));
		for (const Vehicle::FReadoutLine& Line : Panel.Lines)
		{
			Shape.Add(Line.Fraction >= 0.0 ? 1 : 0);
		}
	}
	Shape.Add(FMath::Min(static_cast<int32>(Readout.Events.size()), MaxVisibleEvents));
	Shape.Add(Readout.Notice.empty() ? 0 : 1);
	return Shape;
}

void SFlightConsoles::RebuildLayout()
{
	LayoutShape = ComputeLayoutShape();

	// Metade dos painéis à esquerda; o resto e os eventos à direita, deixando o foguete livre no centro.
	const int32 PanelCount = static_cast<int32>(Readout.Panels.size());
	const int32 LeftCount = (PanelCount + 1) / 2;

	TSharedRef<SVerticalBox> LeftColumn = SNew(SVerticalBox);
	TSharedRef<SVerticalBox> RightColumn = SNew(SVerticalBox);
	for (int32 PanelIndex = 0; PanelIndex < PanelCount; ++PanelIndex)
	{
		TSharedRef<SVerticalBox> Column = PanelIndex < LeftCount ? LeftColumn : RightColumn;
		Column->AddSlot().AutoHeight().Padding(0.0f, 0.0f, 0.0f, ConsoleGap)[MakePanel(PanelIndex)];
	}
	if (!Readout.Events.empty())
	{
		RightColumn->AddSlot().AutoHeight()[MakeEventsPanel()];
	}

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
				SNew(SBox).WidthOverride(ConsoleLeftColumnWidth)[LeftColumn]
			]
			+ SHorizontalBox::Slot().FillWidth(1.0f)
			[
				SNew(SSpacer)
			]
			+ SHorizontalBox::Slot().AutoWidth()
			[
				SNew(SBox).WidthOverride(ConsoleRightColumnWidth)[RightColumn]
			]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.0f, 0.0f, 0.0f, 28.0f)
		[
			MakeNotice()
		]
	];
}

TSharedRef<SWidget> SFlightConsoles::MakeHeader()
{
	auto Caption = [](const TCHAR* Text)
	{
		return SNew(STextBlock).Text(FText::FromString(Text)).Font(Font("Regular", 8)).ColorAndOpacity(ConsoleLabel);
	};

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
					SNew(STextBlock).Text(ToText("CONTROLE DE MISSÃO")).Font(Font("Bold", 11)).ColorAndOpacity(ConsoleText)
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(STextBlock)
					.Text_Lambda([this] { return ToText(Readout.VehicleName + "  ·  " + Readout.SiteName); })
					.Font(Font("Regular", 10))
					.ColorAndOpacity(ConsoleLabel)
				]
			]
			+ SHorizontalBox::Slot().FillWidth(1.0f)
			[
				SNew(SSpacer)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(20.0f, 0.0f)
			[
				SNew(STextBlock)
				.Text_Lambda([this] { return ToText(Readout.Clock); })
				.Font(Font("Mono", 24))
				.ColorAndOpacity(ConsoleText)
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(20.0f, 0.0f)
			[
				SNew(SBox).MinDesiredWidth(230.0f)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[Caption(TEXT("FASE"))]
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(STextBlock)
						.Text_Lambda([this] { return ToText(Readout.PhaseText); })
						.Font(Font("Bold", 11))
						.ColorAndOpacity(ConsoleText)
					]
				]
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(20.0f, 0.0f)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[Caption(TEXT("TEMPO"))]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(STextBlock)
					.Text_Lambda([this] { return ToText(Readout.WarpText); })
					.Font(Font("Mono", 13))
					.ColorAndOpacity(ConsoleText)
				]
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(20.0f, 0.0f, 0.0f, 0.0f)
			[
				SNew(SBorder)
				.BorderImage(SolidBrush())
				.BorderBackgroundColor_Lambda([this] { return FSlateColor(StatusColor(Readout.Status)); })
				.Padding(FMargin(14.0f, 6.0f))
				[
					SNew(STextBlock)
					.Text_Lambda([this] { return ToText(Readout.StatusText); })
					.Font(Font("Bold", 12))
					.ColorAndOpacity(ConsoleChipText)
				]
			]
		];
}

const Vehicle::FReadoutLine* SFlightConsoles::FindLine(int32 PanelIndex, int32 LineIndex) const
{
	if (PanelIndex < 0 || PanelIndex >= static_cast<int32>(Readout.Panels.size()))
	{
		return nullptr;
	}
	const std::vector<Vehicle::FReadoutLine>& Lines = Readout.Panels[PanelIndex].Lines;
	return LineIndex >= 0 && LineIndex < static_cast<int32>(Lines.size()) ? &Lines[LineIndex] : nullptr;
}

const Vehicle::FReadoutEvent* SFlightConsoles::FindVisibleEvent(int32 VisibleIndex) const
{
	// O registro mostra os eventos mais recentes, sempre em ordem cronológica.
	const int32 EventCount = static_cast<int32>(Readout.Events.size());
	const int32 First = FMath::Max(0, EventCount - MaxVisibleEvents);
	const int32 Index = First + VisibleIndex;
	return Index < EventCount ? &Readout.Events[Index] : nullptr;
}

TSharedRef<SWidget> SFlightConsoles::MakePanel(int32 PanelIndex)
{
	TSharedRef<SVerticalBox> Lines = SNew(SVerticalBox);
	const int32 LineCount = static_cast<int32>(Readout.Panels[PanelIndex].Lines.size());
	for (int32 LineIndex = 0; LineIndex < LineCount; ++LineIndex)
	{
		Lines->AddSlot().AutoHeight().Padding(0.0f, 2.0f)[MakeLine(PanelIndex, LineIndex)];
	}
	return MakePanelFrame(ToText(Readout.Panels[PanelIndex].Title), Lines);
}

TSharedRef<SWidget> SFlightConsoles::MakeLine(int32 PanelIndex, int32 LineIndex)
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

	TSharedRef<SVerticalBox> Box = SNew(SVerticalBox)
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
				SNew(SBox).WidthOverride(ConsoleUnitWidth)
				[
					SNew(STextBlock).Text_Lambda(LineText(&Vehicle::FReadoutLine::Unit)).Font(Font("Mono", 10)).ColorAndOpacity(ConsoleLabel)
				]
			]
		];

	const Vehicle::FReadoutLine* Line = FindLine(PanelIndex, LineIndex);
	if (Line && Line->Fraction >= 0.0)
	{
		Box->AddSlot().AutoHeight().Padding(0.0f, 3.0f, ConsoleUnitWidth + 6.0f, 2.0f)
		[
			SNew(SBox).HeightOverride(ConsoleBarHeight)
			[
				SNew(SProgressBar)
				.Style(&BarStyle())
				.BorderPadding(FVector2D::ZeroVector)
				.Percent_Lambda([this, PanelIndex, LineIndex]
				{
					const Vehicle::FReadoutLine* Current = FindLine(PanelIndex, LineIndex);
					return Current ? TOptional<float>(static_cast<float>(Current->Fraction)) : TOptional<float>(0.0f);
				})
				.FillColorAndOpacity_Lambda(LineColor)
			]
		];
	}
	return Box;
}

TSharedRef<SWidget> SFlightConsoles::MakeEventsPanel()
{
	TSharedRef<SVerticalBox> Lines = SNew(SVerticalBox);
	const int32 VisibleCount = FMath::Min(static_cast<int32>(Readout.Events.size()), MaxVisibleEvents);
	for (int32 VisibleIndex = 0; VisibleIndex < VisibleCount; ++VisibleIndex)
	{
		Lines->AddSlot().AutoHeight().Padding(0.0f, 2.0f)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()
			[
				SNew(SBox).WidthOverride(ConsoleEventClockWidth)
				[
					SNew(STextBlock)
					.Text_Lambda([this, VisibleIndex]
					{
						const Vehicle::FReadoutEvent* Event = FindVisibleEvent(VisibleIndex);
						return Event ? ToText(Event->Clock) : FText::GetEmpty();
					})
					.Font(Font("Mono", 10))
					.ColorAndOpacity(ConsoleLabel)
				]
			]
			+ SHorizontalBox::Slot().FillWidth(1.0f)
			[
				SNew(STextBlock)
				.Text_Lambda([this, VisibleIndex]
				{
					const Vehicle::FReadoutEvent* Event = FindVisibleEvent(VisibleIndex);
					return Event ? ToText(Event->Text) : FText::GetEmpty();
				})
				.Font(Font("Regular", 10))
				.ColorAndOpacity_Lambda([this, VisibleIndex]
				{
					// Eventos nominais em texto comum; só atenção e falha ganham cor.
					const Vehicle::FReadoutEvent* Event = FindVisibleEvent(VisibleIndex);
					const bool bAlert = Event && Event->Status != Vehicle::EReadoutStatus::Nominal;
					return FSlateColor(bAlert ? StatusColor(Event->Status) : ConsoleText);
				})
			]
		];
	}
	return MakePanelFrame(FText::FromString(TEXT("EVENTOS")), Lines);
}

TSharedRef<SWidget> SFlightConsoles::MakeNotice()
{
	if (Readout.Notice.empty())
	{
		return SNullWidget::NullWidget;
	}
	return SNew(SBorder)
		.BorderImage(SolidBrush())
		.BorderBackgroundColor(ConsoleHeaderBackground)
		.Padding(FMargin(18.0f, 10.0f))
		[
			SNew(STextBlock)
			.Text_Lambda([this] { return ToText(Readout.Notice); })
			.Font(Font("Regular", 12))
			.ColorAndOpacity(ConsoleText)
		];
}
