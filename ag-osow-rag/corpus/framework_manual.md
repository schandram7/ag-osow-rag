<!-- source: Manual: Evaluation Framework to Identify California's Critical Ag-related Network Components -->

Manual

Evaluation framework to identify California’s critical (key) ag-related network components

Author(s): Shailesh Chandra and Benny Herrera

California State University Long Beach

Evaluation Framework Documentation

This document provides an overview of the components within the evaluation framework, which is implemented as a Microsoft Excel-based tool. Detailed documentation on the Failure Mode and Effects Analysis (FMEA) methodology and the supporting calculations is available in Task 3 of this project.

Various sections of the tool are explained as follows:

## General Information

1. General Information – The first sheet offers an overview of the tool's purpose. See the screenshot below for reference.

Figure 1: General information sheet

## Input Sheet

2. Input Sheet - This sheet is designed for users to input corridor and component details for criticality analysis. The instructions are provided in steps, along with a screenshot of the sheet below:

- Step 1: Enter details about the agricultural corridor route or corridor segment.

- Step 2: Input information related to the heavy vehicle agricultural network component. Review the results in the Output sheet.

Figure 2: Input sheet

By default, all corridor attributes (measures and metrics) are assumed to be satisfied. However, if any measure or metric under Step 1 is marked as "No" for a given corridor, it increases the criticality of that corridor (adds a weight of 1 , thereby affecting the associated infrastructure component.

## Output Sheet

3. Output Sheet - This sheet presents details on the critical bridge or ramp identified through the applied FMEA framework. See the screenshot below:

## Calculations Sheet

4. Calculations Sheet - This sheet contains the Risk Priority Number (RPN) calculations for corridor components. It is intended for review purposes only, to verify the computations based on the data entered in the Input Sheet. The RPN is calculated using the formula: RPN = Occurrence × Detectability × Severity.

## Practice Example

5. Practice Example

This example demonstrates how the tool can be used as part of an evaluation framework to identify critical components of California’s ag-related truck network. The data shown is derived from the current research project. The Appendix provides a list of alternative measures and metrics that can be applied in Step 1. The metrics currently used in the Step 1 table may be substituted with any of the options listed in the Appendix.

INPUT sheet

1. Step 1: With reference to the first table in the tool in the Input sheet:

- Enter the year of analysis: 2025. See example below.

- Enter Agriculture Corridor/Route Name: SR-99, US-101, I-10, I-5 and I-15. See screenshot below.

- Consider ‘Safety’ measure - Were there zero crashes involving Ag-related trucks in the analysis year and the past five years? Input: Yes/No. No, for all. Preliminary research showed that ag-related or farm trucks were at least involved in a crash. See screenshot below.

- Consider ‘Overall Physical Condition’ measure - Is the structural status considered 'Good'? Input: Yes/No: Yes (assumed), since corridors are considered suitable for trucks. See screenshot below.

- Consider ‘Route Reliability’ measure - Is the average speed of Ag-related trucks above the desirable limit? Input: Yes/No. Yes (assumed). See screenshot below.

- Consider ‘Multimodal Connectivity’ measure - Is access to intermodal facilities (e.g., ports, rail connections) and coordination among truck-rail-port systems satisfactory? Input: Yes/No. Yes (assumed), for efficient agriculture supply chain. See screenshot below.

- Consider ‘Economic Competitiveness’ measure - Is the Ag-related freight truck volume satisfactory compared to the previous year? Input: Yes/No. Yes (assumed), for continuous growth in traffic and agricultural produce. See screenshot below.

2. Step 2: Enter component-specific information for each corridor or route.

This section allows input for up to ten components of the agricultural vehicle network infrastructure.

- Component ID: Enter any number, name, or a combination of both (up to ten IDs).

- Component Name: Specify the names of infrastructure elements such as ramps or bridges relevant to this project.

- Component Type: Indicate the type of component (e.g., ramp or bridge) based on available data from this research.

- Component County Name: Enter the name of the county where the component is located.

The identifiers mentioned above are for reference purposes only and are not used in the Risk Priority Number (RPN) calculations. Refer to the screenshot below for a visual example of these inputs.

- Enter corridor information for the location of each component and retrieve relevant details from the Step 1 table above.

- If the component is a bridge, provide the year it was built, the current year, and its condition (default is "Poor"; note that condition is not used in the RPN calculation).

- If the component is a ramp, enter the number of permit requests associated with it.

- Leave any cell blank if the information is unavailable for a given component.

Refer to the screenshot below for clarification.

OUTPUT sheet

The output sheet displays the critical components (e.g., bridges, ramps) along with their corresponding RPN values. Components identified as high-risk are highlighted with a red band in the designated column of the table below.

Interpretation of Results: In the example shown above, using data from this research, the bridge (ID: 1209) located on I-5 in Los Angeles County emerges as the most critical component for maintenance and preservation, with an RPN of 443 - ranking highest among all bridges and ramps evaluated for ag-related truck movement. The second most critical component is the ramp (CO Rd 33 W/B On Ramp I-5S, RPN of 100) situated on I-5 in Glenn County.

## Appendix

6. Appendix – Measures and Metrics

List of Measures and Metrics

| Measure | Metric |

| Safety | Number of crashes involving ag-related trucks per year |

| | Crash severity (e.g., fatal, injury, property damage) |

| | Frequency of hazardous material incidents |

| | Presence of safety signage and traffic control devices |

| | Roadway geometry compliance (e.g., shoulder width, turning radius) |

| | Availability of rest areas and emergency pullouts |

| Overall Physical Condition | Pavement condition index |

| | Bridge health index or structural rating |

| | Frequency of maintenance work orders |

| | Drainage adequacy and erosion control |

| | Visual inspection results (e.g., cracking, potholes) |

| | Age of infrastructure (e.g., year built vs. current year) |

| Route Reliability | Average travel time variability for ag-related truck trips |

| | Frequency and duration of delays (due to weather, congestion, or incidents) |

| | Availability of alternate routes during closures |

| | Road and lane closure history |

| | Real-time information system coverage (e.g., signage, alerts) |

| Multimodal Connectivity | Distance to nearest intermodal facility (rail, port, air cargo) |

| | Number of ag-related trucks accessing intermodal nodes |

| | Availability of truck parking near intermodal hubs |

| | Infrastructure compatibility with rail-truck transfer (e.g., loading docks) |

| | Coordination with freight rail and port scheduling systems |

| Economic Competitiveness | Volume of agricultural freight moved annually on the route |

| | Number of permits issued for oversize/overweight ag loads |

| | Cost savings from improved route efficiency (e.g., fuel, labor) |

| | Freight cost per ton-mile for ag products |

| | Support for seasonal surges in agricultural production |
