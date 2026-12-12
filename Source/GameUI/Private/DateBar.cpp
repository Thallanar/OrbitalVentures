#include "DateBar.h"

#include "ConsoleStyle.h"

using namespace ConsoleStyle;

void SDateBar::Construct(const FArguments& InArgs)
{
	Source = InArgs._Source;
	SetVisibility(EVisibility::HitTestInvisible);
	ChildSlot
	.HAlign(HAlign_Center)
	.VAlign(VAlign_Top)
	.Padding(0.0f, 4.0f, 0.0f, 0.0f)
	[
		SNew(SBorder)
		.BorderImage(SolidBrush())
		.BorderBackgroundColor(ConsoleHeaderBackground)
		.Padding(FMargin(14.0f, 6.0f))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					SNew(STextBlock).Text_Lambda([this] { return View.Date; }).Font(Font("Mono", 14)).ColorAndOpacity(ConsoleText)
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(12.0f, 0.0f, 0.0f, 0.0f)
				[
					SNew(STextBlock)
					.Text_Lambda([this] { return View.Speed; })
					.Font(Font("Bold", 11))
					.ColorAndOpacity_Lambda([this] { return FSlateColor(View.bPaused ? ConsoleCaution : ConsoleNominal); })
				]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(STextBlock).Text_Lambda([this] { return View.Weather; }).Font(Font("Regular", 10)).ColorAndOpacity(ConsoleLabel)
			]
		]
	];
}

void SDateBar::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	if (Source)
	{
		View = Source();
	}
}
