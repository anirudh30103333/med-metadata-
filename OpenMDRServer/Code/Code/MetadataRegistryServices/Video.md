<h1 align="center"><img src="https://svgshare.com/i/D9V.svg" alt="Metadata Registry Services" /></h1>
<h4 align="center">Open Source registry designed to provide services for creation, storage and search of Metadata</h4>









## Introduction 

Academic Supervisor: **Prof N D Gangadhar**

Team Members:

1. Chirag Mittal (Team Lead)
2. Harshit Sharma 
3. Rishabh Mittal























## About the Project 

1. Organisations such as Ramaiah Group posses voluminous amount of heterogenous data.
2.  There is a need for organising there knowledge repositories to aid data-driven research
3. To bring this into perspective imagine a library. There are a lot of books that are stored in the shelves. Now if you want to search for a book, it would be a lot tedious to go through each shelf and find the required book. 
4. Using metadata we can keep a registry which can be used to identify the shelf and row number of the book. The user can search for various metadata tags as well and can find the required book.
5. Now, extend this to medical data or for that matter any domain which you can think of. There would be humungous amounts of data with a lot of heterogeneity.
6. There need to build a solution where the problem can be solved.



























## What does Metadata mean?

1. _Metadata is data about data_ in the knowledge repository.
2. Data items can be searched and aggregated with the help of the metadata  

































## What are Metadata Registries?

1. Metadata registries provide the following information about the data items:

   ​	a. Ownership

   ​	b. Descriptive characteristics 

   ​	c. Rules and Policies

   ​	d. Physical Characteristics



























## Proposed Solution 

1. Metadata Registries are employed for representation and search for knowledge in healthcare information (Ex: Meteor Project). 
2. There is a need for developing a MDR for knowledge discovery in KRs
3. We are proposing a metadata registry that can be used to create, search and store the metadata for an organisation. Our aim is to assist data-driven research, which is why each of the functionality will be available as an independent service. 
4. A researcher can write a data mining application using our services as the backend. The advantage is that the researcher need not know the structure of the data store. A simple query will provide the results. _**isn't that cool already?**_



























## Design Components

### SOA

_A loosely coupled architecture designed to meet business needs of an organisation is Service Oriented architecture_

Have a look at the image below for a minute:

Six blind men encounter an elephant – each of the men then describes the elephant a bit differently because they are influenced by their individual experiences

![1558414691447](C:\Users\chira\AppData\Roaming\Typora\typora-user-images\1558414691447.png)

1. The man touching the trunk believes it to be a snake
2. The man touching the tusk believes it to be a spear
3. The man touching the ear believes it to be a fan
4. The man touching the elephant‘s side believes it to be a wall
5. The man touching the tail believes it to be a rope
6. The man touching the legs believes they are trees















### MVC 

MVC or Model-View-Controller framework is an architectural design pattern which is generally used to implement large scale web applications.

![1558414365600](C:\Users\chira\AppData\Roaming\Typora\typora-user-images\1558414365600.png)

`Model`: It maintains the data of the application. Model objects retrieve and store model state in the database. State of the database is nothing but the snapshot of the database at a particular point in time.

`View`: View is a user interface. It displays data using model to the user and provides the user an option to modify that data.

`Controller`: Controller handles the user request. It is the bridge between the model and view of the application

The above image is an apt representation of the architecture

















## Installation Guide

​	https://github.com/mittalchirag/MetadataRegistryServices/blob/master/README.md





















## Demo

























































## End 

