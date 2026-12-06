#pragma once

// O visual comum da sala de controle: as cores, as fontes e a moldura dos painéis, usados pelos consoles do voo e
// pela tela de pré-voo.

#include "Brushes/SlateColorBrush.h"
#include "Styling/CoreStyle.h"
#include "Vehicle/FlightReadout.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#include <string>

namespace ConsoleStyle
{
	// Cores da sala de controle, em sRGB: verde, âmbar e vermelho para go, atenção e falha.
	inline const FLinearColor ConsoleNominal = FLinearColor::FromSRGBColor(FColor(0x5B, 0xE0, 0x84));
	inline const FLinearColor ConsoleCaution = FLinearColor::FromSRGBColor(FColor(0xFF, 0xB8, 0x30));
	inline const FLinearColor ConsoleWarning = FLinearColor::FromSRGBColor(FColor(0xFF, 0x4A, 0x3D));
	inline const FLinearColor ConsoleInactive = FLinearColor::FromSRGBColor(FColor(0x6E, 0x78, 0x80));
	inline const FLinearColor ConsoleText = FLinearColor::FromSRGBColor(FColor(0xE4, 0xEA, 0xEE));
	inline const FLinearColor ConsoleLabel = FLinearColor::FromSRGBColor(FColor(0x9A, 0xA6, 0xAF));
	inline const FLinearColor ConsoleRule = FLinearColor(1.0f, 1.0f, 1.0f, 0.14f);
	inline const FLinearColor ConsolePanelBackground = FLinearColor(0.004f, 0.006f, 0.008f, 0.78f);
	inline const FLinearColor ConsoleHeaderBackground = FLinearColor(0.002f, 0.003f, 0.004f, 0.88f);
	inline const FLinearColor ConsoleChipText = FLinearColor::FromSRGBColor(FColor(0x08, 0x0B, 0x0D));

	inline FText ToText(const std::string& Utf8)
	{
		return FText::FromString(FString(UTF8_TO_TCHAR(Utf8.c_str())));
	}

	inline FLinearColor StatusColor(Vehicle::EReadoutStatus Status)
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

	inline FSlateFontInfo Font(const char* Typeface, int32 Size)
	{
		return FCoreStyle::GetDefaultFontStyle(Typeface, Size);
	}

	inline const FSlateBrush* SolidBrush()
	{
		return FCoreStyle::Get().GetBrush("WhiteBrush");
	}

	inline const FProgressBarStyle& BarStyle()
	{
		static const FProgressBarStyle Style = FProgressBarStyle()
			.SetBackgroundImage(FSlateColorBrush(FLinearColor(1.0f, 1.0f, 1.0f, 0.10f)))
			.SetFillImage(FSlateColorBrush(FLinearColor::White))
			.SetMarqueeImage(FSlateColorBrush(FLinearColor::White));
		return Style;
	}

	inline TSharedRef<SWidget> MakeRule()
	{
		return SNew(SBox).HeightOverride(1.0f)
			[
				SNew(SBorder).BorderImage(SolidBrush()).BorderBackgroundColor(ConsoleRule)
			];
	}

	inline TSharedRef<SWidget> MakePanelFrame(const FText& Title, const TSharedRef<SWidget>& Body)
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
